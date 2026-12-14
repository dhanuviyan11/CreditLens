"""Borrower ORM model."""

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.assessment import CreditAssessment
    from app.db.models.financial_statement import FinancialStatement
    from app.db.models.loan_facility import LoanFacility


class Borrower(Base, TimestampMixin):
    """Corporate borrower entity."""

    __tablename__ = "borrowers"
    __table_args__ = (
        Index("ix_borrowers_industry_code", "industry_code"),
        Index("ix_borrowers_legal_name", "legal_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    legal_name: Mapped[str] = mapped_column(String(255), nullable=False)
    industry_code: Mapped[str] = mapped_column(String(64), nullable=False)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False)
    base_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    statements: Mapped[list["FinancialStatement"]] = relationship(
        back_populates="borrower", cascade="all, delete-orphan"
    )
    facilities: Mapped[list["LoanFacility"]] = relationship(
        back_populates="borrower", cascade="all, delete-orphan"
    )
    assessments: Mapped[list["CreditAssessment"]] = relationship(
        back_populates="borrower", cascade="all, delete-orphan"
    )
