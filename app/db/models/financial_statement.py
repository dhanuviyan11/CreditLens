"""Financial statement and line-item ORM models."""

import uuid
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.borrower import Borrower


class FinancialStatement(Base, TimestampMixin):
    """Standardised financial statement header for a borrower and reporting period."""

    __tablename__ = "financial_statements"
    __table_args__ = (
        CheckConstraint("period_end >= period_start", name="ck_statement_period_valid"),
        UniqueConstraint(
            "borrower_id",
            "period_start",
            "period_end",
            "statement_basis",
            "revision",
            name="uq_statement_borrower_period_basis_rev",
        ),
        Index("ix_financial_statements_borrower_period", "borrower_id", "period_end"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    borrower_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("borrowers.id", ondelete="CASCADE"), nullable=False
    )
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    fiscal_year_label: Mapped[str] = mapped_column(String(32), nullable=False)
    statement_basis: Mapped[str] = mapped_column(String(32), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    unit_scale: Mapped[str] = mapped_column(String(32), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="final", nullable=False)
    revision: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    borrower: Mapped["Borrower"] = relationship(back_populates="statements")
    line_items: Mapped[list["FinancialLineItem"]] = relationship(
        back_populates="statement", cascade="all, delete-orphan"
    )


class FinancialLineItem(Base, TimestampMixin):
    """Standardised line item belonging to a financial statement."""

    __tablename__ = "financial_line_items"
    __table_args__ = (
        UniqueConstraint("statement_id", "metric_code", name="uq_line_item_statement_metric"),
        CheckConstraint(
            "(is_missing = true AND amount IS NULL) OR (is_missing = false AND amount IS NOT NULL)",
            name="ck_line_item_missing_amount",
        ),
        Index("ix_financial_line_items_statement_id", "statement_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    statement_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("financial_statements.id", ondelete="CASCADE"),
        nullable=False,
    )
    metric_code: Mapped[str] = mapped_column(String(64), nullable=False)
    reported_label: Mapped[str] = mapped_column(String(255), nullable=False)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(20, 4), nullable=True)
    is_missing: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_derived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    derivation_formula: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    statement: Mapped["FinancialStatement"] = relationship(back_populates="line_items")
