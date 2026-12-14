"""Configurable, transparent rule-based credit scorecard.

NOTE: All weights, thresholds, and risk bands are illustrative educational
simulations only. A scorecard score is NOT a probability-of-default (PD)
estimate and does NOT represent any real bank's underwriting policy.
"""

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.domain.enums import AssessmentStatus, CalculationStatus, ReasonImpact, RiskBand
from app.domain.value_objects import MetricResult


@dataclass(frozen=True)
class ScorecardReason:
    """Explainability reason emitted by a scorecard component."""

    category: str
    reason_code: str
    description: str
    impact: ReasonImpact
    contribution: Decimal | None = None


@dataclass(frozen=True)
class ScorecardConfig:
    """Versioned scorecard configuration validated at load time."""

    version_name: str
    weights: dict[str, Decimal]
    industry_overrides: dict[str, dict[str, Any]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        required = {
            "liquidity",
            "leverage",
            "profitability",
            "debt_servicing",
            "cash_flow_quality",
        }
        if set(self.weights.keys()) != required:
            raise ValueError(f"Scorecard weights must contain exactly {sorted(required)}")
        total = sum(self.weights.values(), Decimal("0"))
        if total != Decimal("100"):
            raise ValueError(f"Scorecard weights must sum to 100, got {total}")
        for name, w in self.weights.items():
            if w < 0 or w > 100:
                raise ValueError(f"Weight '{name}' must be between 0 and 100")

    def to_dict(self) -> dict[str, Any]:
        return {
            "version_name": self.version_name,
            "weights": {k: str(v) for k, v in self.weights.items()},
            "industry_overrides": self.industry_overrides,
            "disclaimer": (
                "Illustrative educational weights and thresholds only; "
                "not a bank policy or PD estimate."
            ),
        }


DEFAULT_SCORECARD_CONFIG = ScorecardConfig(
    version_name="illustrative-v1.0.0",
    weights={
        "liquidity": Decimal("15"),
        "leverage": Decimal("25"),
        "profitability": Decimal("20"),
        "debt_servicing": Decimal("25"),
        "cash_flow_quality": Decimal("15"),
    },
)


@dataclass(frozen=True)
class ScorecardOutput:
    """Deterministic output of scorecard evaluation."""

    version_name: str
    status: AssessmentStatus
    total_score: Decimal | None
    risk_band: RiskBand
    component_scores: dict[str, Decimal | None]
    reasons: list[ScorecardReason]
    warnings: list[str]
    assumptions: dict[str, Any]


def _score_higher_better(val: Decimal, bands: list[tuple[Decimal, Decimal]]) -> Decimal:
    """Return score from descending (threshold, score) bands."""
    for threshold, score in bands:
        if val >= threshold:
            return score
    return Decimal("10")


def _score_lower_better(val: Decimal, bands: list[tuple[Decimal, Decimal]]) -> Decimal:
    """Return score from ascending (threshold, score) bands."""
    for threshold, score in bands:
        if val <= threshold:
            return score
    return Decimal("10")


def _band_from_score(score: Decimal) -> RiskBand:
    if score >= Decimal("80"):
        return RiskBand.LOW
    if score >= Decimal("65"):
        return RiskBand.MODERATE
    if score >= Decimal("50"):
        return RiskBand.ELEVATED
    if score >= Decimal("35"):
        return RiskBand.HIGH
    return RiskBand.CRITICAL


def evaluate_scorecard(
    metrics: dict[str, MetricResult],
    config: ScorecardConfig = DEFAULT_SCORECARD_CONFIG,
    *,
    industry_code: str | None = None,
) -> ScorecardOutput:
    """Evaluate deterministic scorecard from computed financial metrics."""
    component_scores: dict[str, Decimal | None] = {}
    reasons: list[ScorecardReason] = []
    warnings: list[str] = ["Illustrative educational scorecard only; score is not a PD estimate."]
    missing_components: list[str] = []

    # 1. Liquidity (current_ratio, quick_ratio)
    cr = metrics.get("current_ratio")
    qr = metrics.get("quick_ratio")
    liq_parts: list[Decimal] = []
    if cr and cr.status == CalculationStatus.OK and cr.value is not None:
        s = _score_higher_better(
            cr.value,
            [
                (Decimal("2.0"), Decimal("100")),
                (Decimal("1.5"), Decimal("80")),
                (Decimal("1.1"), Decimal("60")),
                (Decimal("0.8"), Decimal("35")),
            ],
        )
        liq_parts.append(s)
        reasons.append(
            ScorecardReason(
                category="liquidity",
                reason_code="LIQ_CURRENT_RATIO",
                description=f"Current ratio is {cr.value}x.",
                impact=(
                    ReasonImpact.POSITIVE
                    if s >= 70
                    else (ReasonImpact.NEUTRAL if s >= 50 else ReasonImpact.NEGATIVE)
                ),
                contribution=s,
            )
        )
    if qr and qr.status == CalculationStatus.OK and qr.value is not None:
        s = _score_higher_better(
            qr.value,
            [
                (Decimal("1.5"), Decimal("100")),
                (Decimal("1.0"), Decimal("80")),
                (Decimal("0.75"), Decimal("55")),
                (Decimal("0.5"), Decimal("30")),
            ],
        )
        liq_parts.append(s)
    if not liq_parts:
        component_scores["liquidity"] = None
        missing_components.append("liquidity")
        reasons.append(
            ScorecardReason(
                category="liquidity",
                reason_code="LIQ_MISSING",
                description="Liquidity metrics missing or not calculable.",
                impact=ReasonImpact.NEGATIVE,
            )
        )
    else:
        component_scores["liquidity"] = (sum(liq_parts) / Decimal(len(liq_parts))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    # 2. Leverage (debt_to_equity)
    dte = metrics.get("debt_to_equity")
    if dte and dte.status == CalculationStatus.NOT_MEANINGFUL:
        component_scores["leverage"] = Decimal("0.00")
        reasons.append(
            ScorecardReason(
                category="leverage",
                reason_code="LEV_NEGATIVE_EQUITY",
                description="Negative total equity; leverage risk flagged critical.",
                impact=ReasonImpact.NEGATIVE,
                contribution=Decimal("0.00"),
            )
        )
        warnings.append("Negative equity resulted in 0.00 leverage component score.")
    elif dte and dte.status == CalculationStatus.OK and dte.value is not None:
        s = _score_lower_better(
            dte.value,
            [
                (Decimal("0.5"), Decimal("100")),
                (Decimal("1.0"), Decimal("80")),
                (Decimal("2.0"), Decimal("55")),
                (Decimal("3.5"), Decimal("30")),
            ],
        )
        component_scores["leverage"] = s.quantize(Decimal("0.01"))
        reasons.append(
            ScorecardReason(
                category="leverage",
                reason_code="LEV_DEBT_TO_EQUITY",
                description=f"Debt-to-equity is {dte.value}x.",
                impact=(
                    ReasonImpact.POSITIVE
                    if s >= 70
                    else (ReasonImpact.NEUTRAL if s >= 50 else ReasonImpact.NEGATIVE)
                ),
                contribution=s,
            )
        )
    else:
        component_scores["leverage"] = None
        missing_components.append("leverage")
        reasons.append(
            ScorecardReason(
                category="leverage",
                reason_code="LEV_MISSING",
                description="Debt-to-equity missing or not calculable.",
                impact=ReasonImpact.NEGATIVE,
            )
        )

    # 3. Profitability (ebitda_margin, net_profit_margin)
    ebitda_m = metrics.get("ebitda_margin")
    npm = metrics.get("net_profit_margin")
    prof_parts: list[Decimal] = []
    if ebitda_m and ebitda_m.status == CalculationStatus.OK and ebitda_m.value is not None:
        s = _score_higher_better(
            ebitda_m.value,
            [
                (Decimal("25"), Decimal("100")),
                (Decimal("15"), Decimal("80")),
                (Decimal("8"), Decimal("55")),
                (Decimal("2"), Decimal("30")),
            ],
        )
        prof_parts.append(s)
        reasons.append(
            ScorecardReason(
                category="profitability",
                reason_code="PROF_EBITDA_MARGIN",
                description=f"EBITDA margin is {ebitda_m.value}%.",
                impact=(
                    ReasonImpact.POSITIVE
                    if s >= 70
                    else (ReasonImpact.NEUTRAL if s >= 50 else ReasonImpact.NEGATIVE)
                ),
                contribution=s,
            )
        )
    if npm and npm.status == CalculationStatus.OK and npm.value is not None:
        s = _score_higher_better(
            npm.value,
            [
                (Decimal("15"), Decimal("100")),
                (Decimal("8"), Decimal("80")),
                (Decimal("3"), Decimal("55")),
                (Decimal("0"), Decimal("35")),
            ],
        )
        prof_parts.append(s)
    if not prof_parts:
        component_scores["profitability"] = None
        missing_components.append("profitability")
        reasons.append(
            ScorecardReason(
                category="profitability",
                reason_code="PROF_MISSING",
                description="Profitability margins missing or not calculable.",
                impact=ReasonImpact.NEGATIVE,
            )
        )
    else:
        component_scores["profitability"] = (sum(prof_parts) / Decimal(len(prof_parts))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    # 4. Debt servicing (interest_coverage, dscr)
    ic = metrics.get("interest_coverage")
    dscr = metrics.get("dscr")
    ds_parts: list[Decimal] = []
    if ic and ic.status == CalculationStatus.OK and ic.value is not None:
        s = _score_higher_better(
            ic.value,
            [
                (Decimal("5.0"), Decimal("100")),
                (Decimal("3.0"), Decimal("80")),
                (Decimal("1.5"), Decimal("55")),
                (Decimal("1.0"), Decimal("30")),
            ],
        )
        ds_parts.append(s)
        reasons.append(
            ScorecardReason(
                category="debt_servicing",
                reason_code="DS_INTEREST_COVERAGE",
                description=f"Interest coverage is {ic.value}x.",
                impact=(
                    ReasonImpact.POSITIVE
                    if s >= 70
                    else (ReasonImpact.NEUTRAL if s >= 50 else ReasonImpact.NEGATIVE)
                ),
                contribution=s,
            )
        )
    if dscr and dscr.status == CalculationStatus.OK and dscr.value is not None:
        s = _score_higher_better(
            dscr.value,
            [
                (Decimal("2.0"), Decimal("100")),
                (Decimal("1.4"), Decimal("80")),
                (Decimal("1.1"), Decimal("55")),
                (Decimal("0.9"), Decimal("30")),
            ],
        )
        ds_parts.append(s)
        reasons.append(
            ScorecardReason(
                category="debt_servicing",
                reason_code="DS_DSCR",
                description=f"DSCR is {dscr.value}x.",
                impact=(
                    ReasonImpact.POSITIVE
                    if s >= 70
                    else (ReasonImpact.NEUTRAL if s >= 50 else ReasonImpact.NEGATIVE)
                ),
                contribution=s,
            )
        )
    if not ds_parts:
        component_scores["debt_servicing"] = None
        missing_components.append("debt_servicing")
        reasons.append(
            ScorecardReason(
                category="debt_servicing",
                reason_code="DS_MISSING",
                description="Debt servicing metrics missing or not calculable.",
                impact=ReasonImpact.NEGATIVE,
            )
        )
    else:
        component_scores["debt_servicing"] = (sum(ds_parts) / Decimal(len(ds_parts))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    # 5. Cash flow quality (ocf_to_total_debt, free_cash_flow)
    ocf_debt = metrics.get("ocf_to_total_debt")
    fcf = metrics.get("free_cash_flow")
    cf_parts: list[Decimal] = []
    if ocf_debt and ocf_debt.status == CalculationStatus.OK and ocf_debt.value is not None:
        s = _score_higher_better(
            ocf_debt.value,
            [
                (Decimal("0.5"), Decimal("100")),
                (Decimal("0.25"), Decimal("80")),
                (Decimal("0.1"), Decimal("55")),
                (Decimal("0.0"), Decimal("30")),
            ],
        )
        cf_parts.append(s)
        reasons.append(
            ScorecardReason(
                category="cash_flow_quality",
                reason_code="CF_OCF_TO_DEBT",
                description=f"OCF to total debt is {ocf_debt.value}x.",
                impact=(
                    ReasonImpact.POSITIVE
                    if s >= 70
                    else (ReasonImpact.NEUTRAL if s >= 50 else ReasonImpact.NEGATIVE)
                ),
                contribution=s,
            )
        )
    if fcf and fcf.status == CalculationStatus.OK and fcf.value is not None:
        s = Decimal("80") if fcf.value > 0 else (Decimal("50") if fcf.value == 0 else Decimal("20"))
        cf_parts.append(s)
    if not cf_parts:
        component_scores["cash_flow_quality"] = None
        missing_components.append("cash_flow_quality")
        reasons.append(
            ScorecardReason(
                category="cash_flow_quality",
                reason_code="CF_MISSING",
                description="Cash flow quality metrics missing or not calculable.",
                impact=ReasonImpact.NEGATIVE,
            )
        )
    else:
        component_scores["cash_flow_quality"] = (sum(cf_parts) / Decimal(len(cf_parts))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    if missing_components:
        warnings.append(
            f"Assessment incomplete due to missing critical components: "
            f"{', '.join(missing_components)}."
        )
        return ScorecardOutput(
            version_name=config.version_name,
            status=AssessmentStatus.INCOMPLETE,
            total_score=None,
            risk_band=RiskBand.INCOMPLETE,
            component_scores=component_scores,
            reasons=reasons,
            warnings=warnings,
            assumptions={
                "weights": {k: str(v) for k, v in config.weights.items()},
                "industry_code": industry_code,
                "missing_data_policy": "incomplete_when_component_missing",
            },
        )

    total = Decimal("0")
    for comp, weight in config.weights.items():
        comp_score = component_scores[comp]
        assert comp_score is not None
        total += comp_score * (weight / Decimal("100"))
    total_quant = total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    return ScorecardOutput(
        version_name=config.version_name,
        status=AssessmentStatus.COMPLETE,
        total_score=total_quant,
        risk_band=_band_from_score(total_quant),
        component_scores=component_scores,
        reasons=reasons,
        warnings=warnings,
        assumptions={
            "weights": {k: str(v) for k, v in config.weights.items()},
            "industry_code": industry_code,
            "missing_data_policy": "incomplete_when_component_missing",
        },
    )
