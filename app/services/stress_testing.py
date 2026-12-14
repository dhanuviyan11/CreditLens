"""Pure scenario-based stress testing engine.

Clones baseline FinancialStatementInput without mutating source statements,
applies configurable shocks with explicit accounting flow-through rules, and
recomputes all financial metrics and scorecard outputs.
"""

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.domain.entities import FinancialStatementInput
from app.domain.enums import MetricCode
from app.domain.value_objects import LineItemInput
from app.services.financial_metrics import compute_all_metrics
from app.services.scorecard import DEFAULT_SCORECARD_CONFIG, evaluate_scorecard

MONEY_QUANT = Decimal("0.0001")
HUNDRED = Decimal("100")
BPS_DIVISOR = Decimal("10000")


@dataclass(frozen=True)
class StressScenarioConfig:
    """Validated stress scenario parameters."""

    name: str
    description: str
    revenue_shock_pct: Decimal = Decimal("0")
    operating_cost_shock_pct: Decimal = Decimal("0")
    interest_rate_shock_bps: Decimal = Decimal("0")
    receivables_delay_days: int = 0

    def __post_init__(self) -> None:
        if self.revenue_shock_pct < Decimal("-90") or self.revenue_shock_pct > Decimal("100"):
            raise ValueError("revenue_shock_pct must be between -90 and 100")
        if self.operating_cost_shock_pct < Decimal(
            "-50"
        ) or self.operating_cost_shock_pct > Decimal("200"):
            raise ValueError("operating_cost_shock_pct must be between -50 and 200")
        if self.interest_rate_shock_bps < Decimal("-500") or self.interest_rate_shock_bps > Decimal(
            "2000"
        ):
            raise ValueError("interest_rate_shock_bps must be between -500 and 2000")
        if self.receivables_delay_days < 0 or self.receivables_delay_days > 365:
            raise ValueError("receivables_delay_days must be between 0 and 365")

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "revenue_shock_pct": str(self.revenue_shock_pct),
            "operating_cost_shock_pct": str(self.operating_cost_shock_pct),
            "interest_rate_shock_bps": str(self.interest_rate_shock_bps),
            "receivables_delay_days": self.receivables_delay_days,
        }


@dataclass(frozen=True)
class StressTestComparison:
    """Baseline vs. stressed metric and scorecard comparison."""

    scenario: StressScenarioConfig
    baseline_metrics: dict[str, Any]
    stressed_metrics: dict[str, Any]
    baseline_score: Decimal | None
    stressed_score: Decimal | None
    baseline_risk_band: str
    stressed_risk_band: str
    warnings: list[str] = field(default_factory=list)


def _clone_items(stmt: FinancialStatementInput) -> dict[str, LineItemInput]:
    return {
        k: LineItemInput(
            metric_code=v.metric_code,
            amount=v.amount,
            is_missing=v.is_missing,
            is_derived=v.is_derived,
            derivation_formula=v.derivation_formula,
            notes=v.notes,
        )
        for k, v in stmt.items.items()
    }


def _set_amount(items: dict[str, LineItemInput], code: str, new_amount: Decimal, note: str) -> None:
    existing = items.get(code)
    items[code] = LineItemInput(
        metric_code=code,
        amount=new_amount.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
        is_missing=False,
        is_derived=True if existing is None else existing.is_derived,
        derivation_formula=note,
        notes=note,
    )


def run_stress_test(
    baseline_stmt: FinancialStatementInput,
    scenario: StressScenarioConfig,
    *,
    prior_stmt: FinancialStatementInput | None = None,
    industry_code: str | None = None,
) -> StressTestComparison:
    """Apply scenario shocks to a copy of baseline_stmt and compare metrics/scorecard."""
    baseline_metrics = compute_all_metrics(baseline_stmt, prior_stmt)
    baseline_sc = evaluate_scorecard(
        baseline_metrics, DEFAULT_SCORECARD_CONFIG, industry_code=industry_code
    )

    items = _clone_items(baseline_stmt)
    warnings: list[str] = []

    rev = baseline_stmt.get_value(MetricCode.REVENUE.value)
    ebitda = baseline_stmt.get_value(MetricCode.EBITDA.value)
    ebit = baseline_stmt.get_value(MetricCode.EBIT.value)
    fin_cost = baseline_stmt.get_value(MetricCode.FINANCE_COST.value)
    pat = baseline_stmt.get_value(MetricCode.PROFIT_AFTER_PAT.value)
    ocf = baseline_stmt.get_value(MetricCode.OPERATING_CASH_FLOW.value)
    st_debt = baseline_stmt.get_value(MetricCode.SHORT_TERM_BORROWINGS.value)
    lt_debt = baseline_stmt.get_value(MetricCode.LONG_TERM_BORROWINGS.value)
    interest_due = baseline_stmt.get_value(MetricCode.INTEREST_DUE.value)

    rev_delta = Decimal("0")
    if rev is not None and scenario.revenue_shock_pct != 0:
        rev_delta = rev * (scenario.revenue_shock_pct / HUNDRED)
        _set_amount(
            items,
            MetricCode.REVENUE.value,
            rev + rev_delta,
            f"stressed_revenue ({scenario.revenue_shock_pct}%)",
        )
    elif scenario.revenue_shock_pct != 0:
        warnings.append("Revenue is missing; revenue shock could not be applied.")

    # Operating cost shock
    cost_delta = Decimal("0")
    cogs = baseline_stmt.get_value(MetricCode.COST_OF_GOODS_SOLD.value)
    opex = baseline_stmt.get_value(MetricCode.OPERATING_EXPENSES.value)
    if scenario.operating_cost_shock_pct != 0:
        shock_mult = scenario.operating_cost_shock_pct / HUNDRED
        if cogs is not None or opex is not None:
            if cogs is not None:
                d = cogs * shock_mult
                cost_delta += d
                _set_amount(items, MetricCode.COST_OF_GOODS_SOLD.value, cogs + d, "stressed_cogs")
            if opex is not None:
                d = opex * shock_mult
                cost_delta += d
                _set_amount(items, MetricCode.OPERATING_EXPENSES.value, opex + d, "stressed_opex")
        elif rev is not None and ebitda is not None:
            implied_op_cost = rev - ebitda
            cost_delta = implied_op_cost * shock_mult
            warnings.append(
                "COGS/operating_expenses missing; operating cost shock applied to "
                "implied operating cost (revenue - ebitda)."
            )
        else:
            warnings.append(
                "Operating cost inputs missing; operating cost shock could not be applied."
            )

    ebitda_delta = rev_delta - cost_delta
    if ebitda is not None and ebitda_delta != 0:
        _set_amount(items, MetricCode.EBITDA.value, ebitda + ebitda_delta, "stressed_ebitda")
    if ebit is not None and ebitda_delta != 0:
        _set_amount(items, MetricCode.EBIT.value, ebit + ebitda_delta, "stressed_ebit")

    # Interest rate shock
    interest_delta = Decimal("0")
    if scenario.interest_rate_shock_bps != 0:
        if st_debt is not None and lt_debt is not None:
            total_debt = st_debt + lt_debt
            interest_delta = total_debt * (scenario.interest_rate_shock_bps / BPS_DIVISOR)
            if fin_cost is not None:
                _set_amount(
                    items,
                    MetricCode.FINANCE_COST.value,
                    fin_cost + interest_delta,
                    f"stressed_finance_cost (+{scenario.interest_rate_shock_bps}bps)",
                )
            else:
                warnings.append("finance_cost missing; interest shock not reflected in coverage.")
            if interest_due is not None:
                _set_amount(
                    items,
                    MetricCode.INTEREST_DUE.value,
                    max(Decimal("0"), interest_due + interest_delta),
                    "stressed_interest_due",
                )
        else:
            warnings.append(
                "Borrowings missing; interest rate shock could not be applied to debt balance."
            )

    # Flow through to PAT and OCF
    pre_tax_delta = ebitda_delta - interest_delta
    if pat is not None and pre_tax_delta != 0:
        _set_amount(items, MetricCode.PROFIT_AFTER_PAT.value, pat + pre_tax_delta, "stressed_pat")

    wc_delta = Decimal("0")
    if scenario.receivables_delay_days > 0:
        if rev is not None:
            wc_delta = -rev * (Decimal(scenario.receivables_delay_days) / Decimal("365"))
            warnings.append(
                f"Working capital shock applied: {scenario.receivables_delay_days}d collection "
                f"delay reduced OCF by {abs(wc_delta.quantize(MONEY_QUANT))}."
            )
        else:
            warnings.append("Revenue missing; receivables collection delay could not be applied.")

    if ocf is not None and (pre_tax_delta != 0 or wc_delta != 0):
        _set_amount(
            items,
            MetricCode.OPERATING_CASH_FLOW.value,
            ocf + pre_tax_delta + wc_delta,
            "stressed_ocf",
        )

    stressed_stmt = FinancialStatementInput(
        statement_id=baseline_stmt.statement_id,
        borrower_id=baseline_stmt.borrower_id,
        period_start=baseline_stmt.period_start,
        period_end=baseline_stmt.period_end,
        fiscal_year_label=baseline_stmt.fiscal_year_label,
        statement_basis=baseline_stmt.statement_basis,
        currency=baseline_stmt.currency,
        unit_scale=baseline_stmt.unit_scale,
        items=items,
    )
    stressed_metrics = compute_all_metrics(stressed_stmt, prior_stmt)
    stressed_sc = evaluate_scorecard(
        stressed_metrics, DEFAULT_SCORECARD_CONFIG, industry_code=industry_code
    )

    def _serialize_metrics(m_dict: dict[str, Any], sc_out: Any) -> dict[str, Any]:
        return {
            "scorecard": {
                "status": sc_out.status.value,
                "total_score": str(sc_out.total_score) if sc_out.total_score is not None else None,
                "risk_band": sc_out.risk_band.value,
            },
            "metrics": {
                code: {
                    "value": str(m.value) if m.value is not None else None,
                    "unit": m.unit,
                    "status": m.status.value,
                }
                for code, m in m_dict.items()
            },
        }

    return StressTestComparison(
        scenario=scenario,
        baseline_metrics=_serialize_metrics(baseline_metrics, baseline_sc),
        stressed_metrics=_serialize_metrics(stressed_metrics, stressed_sc),
        baseline_score=baseline_sc.total_score,
        stressed_score=stressed_sc.total_score,
        baseline_risk_band=baseline_sc.risk_band.value,
        stressed_risk_band=stressed_sc.risk_band.value,
        warnings=warnings,
    )
