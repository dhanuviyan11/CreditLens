"""Pure Decimal-based EAD, LGD, and simplified Expected Loss calculations.

NOTE: This implements a simplified one-year illustrative Expected Loss
formula (EL = PD * LGD * EAD). It is NOT an IFRS 9 / Ind AS 109 or Basel
regulatory expected credit loss methodology.
"""

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from app.domain.enums import CalculationStatus

MONEY_QUANT = Decimal("0.0001")


@dataclass(frozen=True)
class ExpectedLossResult:
    """Structured output of a simplified expected loss calculation."""

    ead: Decimal | None
    expected_loss: Decimal | None
    pd: Decimal | None
    lgd: Decimal | None
    currency: str
    horizon: str
    status: CalculationStatus
    methodology_note: str
    missing_inputs: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def compute_ead(
    drawn_amount: Decimal | None,
    undrawn_commitment: Decimal | None,
    conversion_factor: Decimal | None,
) -> Decimal:
    """Compute Exposure at Default = drawn + CCF * undrawn."""
    if drawn_amount is None or undrawn_commitment is None or conversion_factor is None:
        raise ValueError("drawn_amount, undrawn_commitment, and conversion_factor are required")
    if drawn_amount < 0 or undrawn_commitment < 0:
        raise ValueError("Exposure amounts must be non-negative")
    if conversion_factor < 0 or conversion_factor > 1:
        raise ValueError("conversion_factor (CCF) must be in [0, 1]")
    return (drawn_amount + conversion_factor * undrawn_commitment).quantize(
        MONEY_QUANT, rounding=ROUND_HALF_UP
    )


def compute_expected_loss(
    *,
    pd: Decimal | None,
    lgd: Decimal | None,
    ead: Decimal | None,
    currency: str,
    horizon: str = "1-year illustrative",
) -> ExpectedLossResult:
    """Compute simplified EL = PD * LGD * EAD without coercing missing inputs to zero."""
    note = (
        "Simplified 1-year illustrative EL (PD * LGD * EAD); "
        "NOT IFRS 9 / Ind AS 109 expected credit loss."
    )
    missing: list[str] = []
    if pd is None:
        missing.append("pd")
    if lgd is None:
        missing.append("lgd")
    if ead is None:
        missing.append("ead")
    if missing:
        return ExpectedLossResult(
            ead=ead,
            expected_loss=None,
            pd=pd,
            lgd=lgd,
            currency=currency,
            horizon=horizon,
            status=CalculationStatus.MISSING_INPUT,
            methodology_note=note,
            missing_inputs=missing,
            warnings=[f"Missing required risk inputs: {', '.join(missing)}."],
        )

    assert pd is not None and lgd is not None and ead is not None
    if pd < 0 or pd > 1:
        raise ValueError(f"PD must be in [0, 1], got {pd}")
    if lgd < 0 or lgd > 1:
        raise ValueError(f"LGD must be in [0, 1], got {lgd}")
    if ead < 0:
        raise ValueError(f"EAD must be non-negative, got {ead}")

    el = (pd * lgd * ead).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
    return ExpectedLossResult(
        ead=ead.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
        expected_loss=el,
        pd=pd,
        lgd=lgd,
        currency=currency,
        horizon=horizon,
        status=CalculationStatus.OK,
        methodology_note=note,
    )
