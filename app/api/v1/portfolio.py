"""Portfolio exposure, concentration, and expected-loss endpoints."""

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.assessment import CreditAssessment
from app.db.session import get_db
from app.domain.enums import RiskBand
from app.repositories.facility_repo import FacilityRepository
from app.schemas.portfolio import (
    ConcentrationBucketRead,
    CurrencyExpectedLossRead,
    CurrencyExposureRead,
    PortfolioConcentrationResponse,
    PortfolioExpectedLossResponse,
    PortfolioExposureResponse,
)
from app.services.portfolio_analytics import (
    FacilityExposureInput,
    aggregate_portfolio_expected_loss,
    aggregate_portfolio_exposure,
    compute_concentration,
)

router = APIRouter(prefix="/portfolio", tags=["portfolio"])

# Illustrative mapping ONLY when caller explicitly requests illustrative band-based PD
ILLUSTRATIVE_BAND_PD: dict[str, Decimal] = {
    RiskBand.LOW.value: Decimal("0.0050"),
    RiskBand.MODERATE.value: Decimal("0.0150"),
    RiskBand.ELEVATED.value: Decimal("0.0400"),
    RiskBand.HIGH.value: Decimal("0.0900"),
    RiskBand.CRITICAL.value: Decimal("0.2000"),
}


def _load_facility_inputs(
    db: Session,
    *,
    illustrative_lgd: Decimal | None = None,
    use_illustrative_band_pd: bool = False,
) -> list[FacilityExposureInput]:
    facilities = FacilityRepository(db).list_all_with_borrower()

    latest_band_by_borrower: dict[uuid.UUID, str] = {}
    if use_illustrative_band_pd:
        assessments = list(
            db.scalars(select(CreditAssessment).order_by(CreditAssessment.assessment_date.desc()))
        )
        for a in assessments:
            if a.borrower_id not in latest_band_by_borrower:
                latest_band_by_borrower[a.borrower_id] = a.risk_band

    result: list[FacilityExposureInput] = []
    for f in facilities:
        pd_val: Decimal | None = None
        if use_illustrative_band_pd:
            band = latest_band_by_borrower.get(f.borrower_id)
            if band:
                pd_val = ILLUSTRATIVE_BAND_PD.get(band)
        result.append(
            FacilityExposureInput(
                facility_id=str(f.id),
                borrower_id=str(f.borrower_id),
                borrower_name=f.borrower.legal_name,
                industry_code=f.borrower.industry_code,
                currency=f.currency,
                committed_amount=f.committed_amount,
                drawn_amount=f.drawn_amount,
                undrawn_commitment=f.undrawn_commitment,
                conversion_factor=f.conversion_factor,
                pd=pd_val,
                lgd=illustrative_lgd,
            )
        )
    return result


@router.get("/exposure", response_model=PortfolioExposureResponse)
def get_portfolio_exposure(db: Session = Depends(get_db)) -> PortfolioExposureResponse:
    """Aggregate drawn, undrawn, committed, and EAD exposure by currency."""
    inputs = _load_facility_inputs(db)
    summaries = aggregate_portfolio_exposure(inputs)
    return PortfolioExposureResponse(
        currencies=[
            CurrencyExposureRead(
                currency=s.currency,
                facility_count=s.facility_count,
                total_committed=s.total_committed,
                total_drawn=s.total_drawn,
                total_undrawn=s.total_undrawn,
                total_ead=s.total_ead,
            )
            for s in summaries
        ],
        note="Exposures grouped by currency without implicit FX conversion.",
    )


@router.get("/concentration", response_model=PortfolioConcentrationResponse)
def get_portfolio_concentration(
    top_n: int = Query(default=5, ge=1, le=50),
    db: Session = Depends(get_db),
) -> PortfolioConcentrationResponse:
    """Return descriptive industry and top-N borrower concentration metrics."""
    inputs = _load_facility_inputs(db)
    conc = compute_concentration(inputs, top_n=top_n)
    return PortfolioConcentrationResponse(
        by_industry=[ConcentrationBucketRead(**b.__dict__) for b in conc["by_industry"]],
        top_borrowers=[ConcentrationBucketRead(**b.__dict__) for b in conc["top_borrowers"]],
        note=(
            "Concentration metrics are descriptive only and are not regulatory capital measures."
        ),
    )


@router.get("/expected-loss", response_model=PortfolioExpectedLossResponse)
def get_portfolio_expected_loss(
    illustrative_lgd: Decimal | None = Query(default=None, ge=0, le=1),
    use_illustrative_band_pd: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> PortfolioExpectedLossResponse:
    """Aggregate simplified 1-year illustrative EL and missing risk-data coverage."""
    inputs = _load_facility_inputs(
        db,
        illustrative_lgd=illustrative_lgd,
        use_illustrative_band_pd=use_illustrative_band_pd,
    )
    summaries = aggregate_portfolio_expected_loss(inputs)
    return PortfolioExpectedLossResponse(
        horizon="1-year illustrative",
        methodology_note=(
            "Simplified 1-year illustrative EL (PD * LGD * EAD); "
            "NOT IFRS 9 / Ind AS 109 or Basel ECL. Missing PD/LGD inputs "
            "are reported as uncovered rather than coerced to zero."
        ),
        currencies=[CurrencyExpectedLossRead(**s.__dict__) for s in summaries],
    )
