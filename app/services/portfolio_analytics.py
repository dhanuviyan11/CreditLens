"""Pure portfolio exposure, concentration, and expected-loss analytics."""

from collections import defaultdict
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from app.domain.enums import CalculationStatus
from app.services.expected_loss import compute_ead, compute_expected_loss

PCT_QUANT = Decimal("0.01")
MONEY_QUANT = Decimal("0.0001")


@dataclass(frozen=True)
class FacilityExposureInput:
    """Pure facility input for portfolio aggregation."""

    facility_id: str
    borrower_id: str
    borrower_name: str
    industry_code: str
    currency: str
    committed_amount: Decimal
    drawn_amount: Decimal
    undrawn_commitment: Decimal
    conversion_factor: Decimal
    pd: Decimal | None = None
    lgd: Decimal | None = None


@dataclass(frozen=True)
class CurrencyExposureSummary:
    """Exposure totals for a single currency."""

    currency: str
    facility_count: int
    total_committed: Decimal
    total_drawn: Decimal
    total_undrawn: Decimal
    total_ead: Decimal


@dataclass(frozen=True)
class ConcentrationBucket:
    """Share of exposure for a borrower or industry within a currency."""

    key: str
    label: str
    currency: str
    drawn_amount: Decimal
    committed_amount: Decimal
    ead_amount: Decimal
    drawn_share_pct: Decimal
    committed_share_pct: Decimal


@dataclass(frozen=True)
class PortfolioExpectedLossSummary:
    """Aggregate expected loss by currency with missing-data coverage."""

    currency: str
    covered_facilities: int
    missing_risk_data_facilities: int
    covered_ead: Decimal
    uncovered_ead: Decimal
    total_expected_loss: Decimal | None
    warnings: list[str] = field(default_factory=list)


def aggregate_portfolio_exposure(
    facilities: list[FacilityExposureInput],
) -> list[CurrencyExposureSummary]:
    """Aggregate committed, drawn, undrawn, and EAD by currency."""
    grouped: dict[str, list[FacilityExposureInput]] = defaultdict(list)
    for f in facilities:
        grouped[f.currency].append(f)

    summaries: list[CurrencyExposureSummary] = []
    for ccy, items in sorted(grouped.items()):
        committed = sum((i.committed_amount for i in items), Decimal("0"))
        drawn = sum((i.drawn_amount for i in items), Decimal("0"))
        undrawn = sum((i.undrawn_commitment for i in items), Decimal("0"))
        ead = sum(
            (compute_ead(i.drawn_amount, i.undrawn_commitment, i.conversion_factor) for i in items),
            Decimal("0"),
        )
        summaries.append(
            CurrencyExposureSummary(
                currency=ccy,
                facility_count=len(items),
                total_committed=committed.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
                total_drawn=drawn.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
                total_undrawn=undrawn.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
                total_ead=ead.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
            )
        )
    return summaries


def compute_concentration(
    facilities: list[FacilityExposureInput],
    *,
    top_n: int = 5,
) -> dict[str, list[ConcentrationBucket]]:
    """Compute descriptive industry and top-N borrower concentration per currency."""
    by_ccy: dict[str, list[FacilityExposureInput]] = defaultdict(list)
    for f in facilities:
        by_ccy[f.currency].append(f)

    borrower_buckets: list[ConcentrationBucket] = []
    industry_buckets: list[ConcentrationBucket] = []

    for ccy, items in sorted(by_ccy.items()):
        tot_drawn = sum((i.drawn_amount for i in items), Decimal("0"))
        tot_comm = sum((i.committed_amount for i in items), Decimal("0"))

        # Industry
        ind_map: dict[str, tuple[Decimal, Decimal, Decimal]] = defaultdict(
            lambda: (Decimal("0"), Decimal("0"), Decimal("0"))
        )
        bor_map: dict[str, tuple[str, Decimal, Decimal, Decimal]] = {}
        for i in items:
            ead = compute_ead(i.drawn_amount, i.undrawn_commitment, i.conversion_factor)
            d0, c0, e0 = ind_map[i.industry_code]
            ind_map[i.industry_code] = (
                d0 + i.drawn_amount,
                c0 + i.committed_amount,
                e0 + ead,
            )
            if i.borrower_id not in bor_map:
                bor_map[i.borrower_id] = (
                    i.borrower_name,
                    Decimal("0"),
                    Decimal("0"),
                    Decimal("0"),
                )
            bname, bd, bc, be = bor_map[i.borrower_id]
            bor_map[i.borrower_id] = (
                bname,
                bd + i.drawn_amount,
                bc + i.committed_amount,
                be + ead,
            )

        for ind, (d, c, e) in sorted(ind_map.items(), key=lambda x: x[1][1], reverse=True):
            industry_buckets.append(
                ConcentrationBucket(
                    key=ind,
                    label=ind,
                    currency=ccy,
                    drawn_amount=d.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
                    committed_amount=c.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
                    ead_amount=e.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
                    drawn_share_pct=((d / tot_drawn) * Decimal("100")).quantize(
                        PCT_QUANT, rounding=ROUND_HALF_UP
                    )
                    if tot_drawn > 0
                    else Decimal("0.00"),
                    committed_share_pct=((c / tot_comm) * Decimal("100")).quantize(
                        PCT_QUANT, rounding=ROUND_HALF_UP
                    )
                    if tot_comm > 0
                    else Decimal("0.00"),
                )
            )

        sorted_bor = sorted(bor_map.items(), key=lambda x: x[1][2], reverse=True)[:top_n]
        for bid, (bname, d, c, e) in sorted_bor:
            borrower_buckets.append(
                ConcentrationBucket(
                    key=bid,
                    label=bname,
                    currency=ccy,
                    drawn_amount=d.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
                    committed_amount=c.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
                    ead_amount=e.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
                    drawn_share_pct=((d / tot_drawn) * Decimal("100")).quantize(
                        PCT_QUANT, rounding=ROUND_HALF_UP
                    )
                    if tot_drawn > 0
                    else Decimal("0.00"),
                    committed_share_pct=((c / tot_comm) * Decimal("100")).quantize(
                        PCT_QUANT, rounding=ROUND_HALF_UP
                    )
                    if tot_comm > 0
                    else Decimal("0.00"),
                )
            )

    return {"by_industry": industry_buckets, "top_borrowers": borrower_buckets}


def aggregate_portfolio_expected_loss(
    facilities: list[FacilityExposureInput],
) -> list[PortfolioExpectedLossSummary]:
    """Aggregate simplified expected loss per currency and report missing risk coverage."""
    by_ccy: dict[str, list[FacilityExposureInput]] = defaultdict(list)
    for f in facilities:
        by_ccy[f.currency].append(f)

    summaries: list[PortfolioExpectedLossSummary] = []
    for ccy, items in sorted(by_ccy.items()):
        covered = 0
        missing = 0
        cov_ead = Decimal("0")
        uncov_ead = Decimal("0")
        tot_el = Decimal("0")

        for item in items:
            ead = compute_ead(item.drawn_amount, item.undrawn_commitment, item.conversion_factor)
            el_res = compute_expected_loss(pd=item.pd, lgd=item.lgd, ead=ead, currency=ccy)
            if el_res.status == CalculationStatus.OK and el_res.expected_loss is not None:
                covered += 1
                cov_ead += ead
                tot_el += el_res.expected_loss
            else:
                missing += 1
                uncov_ead += ead

        warnings: list[str] = []
        if missing > 0:
            warnings.append(
                f"{missing} of {len(items)} facilities lack PD or LGD inputs "
                "and are excluded from expected loss rather than treated as zero."
            )
        summaries.append(
            PortfolioExpectedLossSummary(
                currency=ccy,
                covered_facilities=covered,
                missing_risk_data_facilities=missing,
                covered_ead=cov_ead.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
                uncovered_ead=uncov_ead.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
                total_expected_loss=tot_el.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
                if covered > 0
                else None,
                warnings=warnings,
            )
        )
    return summaries
