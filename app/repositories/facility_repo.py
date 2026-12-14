"""Loan facility repository."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.db.models.loan_facility import LoanFacility
from app.repositories.audit_repo import record_audit_event
from app.schemas.facility import LoanFacilityCreate


class FacilityRepository:
    """Data access for loan facilities."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self, borrower_id: uuid.UUID, payload: LoanFacilityCreate, actor: str = "system"
    ) -> LoanFacility:
        facility = LoanFacility(
            borrower_id=borrower_id,
            facility_type=payload.facility_type.value,
            committed_amount=payload.committed_amount,
            drawn_amount=payload.drawn_amount,
            undrawn_commitment=payload.undrawn_commitment,
            currency=payload.currency,
            interest_rate=payload.interest_rate,
            maturity_date=payload.maturity_date,
            conversion_factor=payload.conversion_factor,
        )
        self.db.add(facility)
        self.db.flush()
        record_audit_event(
            self.db,
            entity_type="loan_facility",
            entity_id=facility.id,
            action="created",
            actor=actor,
            after_state={
                "borrower_id": str(borrower_id),
                "facility_type": facility.facility_type,
                "committed_amount": str(facility.committed_amount),
                "drawn_amount": str(facility.drawn_amount),
                "currency": facility.currency,
            },
        )
        self.db.commit()
        self.db.refresh(facility)
        return facility

    def list_by_borrower(
        self, borrower_id: uuid.UUID, *, limit: int, offset: int
    ) -> tuple[list[LoanFacility], int]:
        count_stmt = select(func.count(LoanFacility.id)).where(
            LoanFacility.borrower_id == borrower_id
        )
        total = self.db.scalar(count_stmt) or 0
        stmt = (
            select(LoanFacility)
            .where(LoanFacility.borrower_id == borrower_id)
            .order_by(LoanFacility.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list(self.db.scalars(stmt))
        return items, total

    def list_all_with_borrower(self) -> list[LoanFacility]:
        stmt = select(LoanFacility).options(joinedload(LoanFacility.borrower))
        return list(self.db.scalars(stmt))
