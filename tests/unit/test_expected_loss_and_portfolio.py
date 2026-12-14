"""Unit tests for EAD, LGD, simplified Expected Loss, and portfolio analytics."""

from decimal import Decimal

import pytest

from app.domain.enums import CalculationStatus
from app.services.expected_loss import compute_ead, compute_expected_loss
from app.services.portfolio_analytics import (
    FacilityExposureInput,
    aggregate_portfolio_expected_loss,
    aggregate_portfolio_exposure,
    compute_concentration,
)


def test_compute_ead_with_ccf() -> None:
    ead = compute_ead(Decimal("60.00"), Decimal("40.00"), Decimal("0.50"))
    assert ead == Decimal("80.0000")


def test_compute_expected_loss_valid_and_invalid_inputs() -> None:
    res = compute_expected_loss(
        pd=Decimal("0.02"),
        lgd=Decimal("0.45"),
        ead=Decimal("1000"),
        currency="INR",
    )
    assert res.status == CalculationStatus.OK
    assert res.expected_loss == Decimal("9.0000")

    missing = compute_expected_loss(
        pd=None, lgd=Decimal("0.45"), ead=Decimal("1000"), currency="INR"
    )
    assert missing.status == CalculationStatus.MISSING_INPUT
    assert missing.expected_loss is None
    assert "pd" in missing.missing_inputs

    with pytest.raises(ValueError, match="PD must be in"):
        compute_expected_loss(
            pd=Decimal("1.5"), lgd=Decimal("0.4"), ead=Decimal("100"), currency="INR"
        )

    with pytest.raises(ValueError, match="LGD must be in"):
        compute_expected_loss(
            pd=Decimal("0.1"), lgd=Decimal("-0.1"), ead=Decimal("100"), currency="INR"
        )

    with pytest.raises(ValueError, match="EAD must be non-negative"):
        compute_expected_loss(
            pd=Decimal("0.1"), lgd=Decimal("0.4"), ead=Decimal("-10"), currency="INR"
        )


def test_portfolio_exposure_concentration_and_missing_coverage() -> None:
    facilities = [
        FacilityExposureInput(
            facility_id="f1",
            borrower_id="b1",
            borrower_name="Alpha",
            industry_code="MANUFACTURING",
            currency="INR",
            committed_amount=Decimal("100"),
            drawn_amount=Decimal("60"),
            undrawn_commitment=Decimal("40"),
            conversion_factor=Decimal("0.50"),
            pd=Decimal("0.01"),
            lgd=Decimal("0.40"),
        ),
        FacilityExposureInput(
            facility_id="f2",
            borrower_id="b2",
            borrower_name="Beta",
            industry_code="IT_SERVICES",
            currency="INR",
            committed_amount=Decimal("100"),
            drawn_amount=Decimal("40"),
            undrawn_commitment=Decimal("60"),
            conversion_factor=Decimal("0.50"),
            pd=None,
            lgd=Decimal("0.40"),
        ),
    ]

    exp = aggregate_portfolio_exposure(facilities)
    assert len(exp) == 1
    assert exp[0].total_committed == Decimal("200.0000")
    assert exp[0].total_drawn == Decimal("100.0000")
    assert exp[0].total_ead == Decimal("150.0000")

    conc = compute_concentration(facilities, top_n=1)
    assert len(conc["by_industry"]) == 2
    assert len(conc["top_borrowers"]) == 1
    assert conc["top_borrowers"][0].label == "Alpha"
    assert conc["top_borrowers"][0].drawn_share_pct == Decimal("60.00")

    el = aggregate_portfolio_expected_loss(facilities)
    assert el[0].covered_facilities == 1
    assert el[0].missing_risk_data_facilities == 1
    assert el[0].covered_ead == Decimal("80.0000")
    assert el[0].uncovered_ead == Decimal("70.0000")
    assert el[0].total_expected_loss == Decimal("0.3200")
