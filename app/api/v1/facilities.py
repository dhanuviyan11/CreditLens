"""Loan facility endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.db.session import get_db
from app.repositories.borrower_repo import BorrowerRepository
from app.repositories.facility_repo import FacilityRepository
from app.schemas.common import PaginatedResponse
from app.schemas.facility import LoanFacilityCreate, LoanFacilityRead
from app.services.expected_loss import compute_ead

router = APIRouter(tags=["facilities"])
settings = get_settings()


def _to_read(f) -> LoanFacilityRead:
    ead = compute_ead(f.drawn_amount, f.undrawn_commitment, f.conversion_factor)
    item = LoanFacilityRead.model_validate(f)
    item.ead = ead
    return item


@router.post(
    "/borrowers/{borrower_id}/facilities",
    response_model=LoanFacilityRead,
    status_code=status.HTTP_201_CREATED,
)
def create_facility(
    borrower_id: uuid.UUID,
    payload: LoanFacilityCreate,
    db: Session = Depends(get_db),
) -> LoanFacilityRead:
    """Register a loan facility for a borrower."""
    if not BorrowerRepository(db).get_by_id(borrower_id):
        raise NotFoundError("Borrower", borrower_id)
    facility = FacilityRepository(db).create(borrower_id, payload)
    return _to_read(facility)


@router.get(
    "/borrowers/{borrower_id}/facilities",
    response_model=PaginatedResponse[LoanFacilityRead],
)
def list_borrower_facilities(
    borrower_id: uuid.UUID,
    limit: int = Query(default=settings.default_page_size, ge=1, le=settings.max_page_size),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> PaginatedResponse[LoanFacilityRead]:
    """List loan facilities for a borrower."""
    if not BorrowerRepository(db).get_by_id(borrower_id):
        raise NotFoundError("Borrower", borrower_id)
    items, total = FacilityRepository(db).list_by_borrower(borrower_id, limit=limit, offset=offset)
    return PaginatedResponse[LoanFacilityRead](
        items=[_to_read(f) for f in items],
        total=total,
        limit=limit,
        offset=offset,
    )
