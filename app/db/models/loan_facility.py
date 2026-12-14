"""Loan facility ORM model."""

import uuid
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.borrower import Borrower


class LoanFacility(Base, TimestampMixin):
    """Credit facility extended to a borrower."""

    __tablename__ = "loan_facilities"
    __table_args__ = (
        CheckConstraint("committed_amount >= 0", name="ck_facility_committed_nonneg"),
        CheckConstraint("drawn_amount >= 0", name="ck_facility_drawn_nonneg"),
        CheckConstraint("undrawn_commitment >= 0", name="ck_facility_undrawn_nonneg"),
        CheckConstraint(
            "conversion_factor >= 0 AND conversion_factor <= 1",
            name="ck_facility_ccf_range",
        ),
        Index("ix_loan_facilities_borrower_id", "borrower_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    borrower_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("borrowers.id", ondelete="CASCADE"), nullable=False
    )
    facility_type: Mapped[str] = mapped_column(String(64), nullable=False)
    committed_amount: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    drawn_amount: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    undrawn_commitment: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    interest_rate: Mapped[Decimal | None] = mapped_column(Numeric(8, 6), nullable=True)
    maturity_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    conversion_factor: Mapped[Decimal] = mapped_column(
        Numeric(5, 4), default=Decimal("0.5000"), nullable=False
    )

    borrower: Mapped["Borrower"] = relationship(back_populates="facilities")
