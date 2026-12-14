"""Pydantic schemas for financial statements and line items."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.enums import (
    MetricCode,
    SourceType,
    StatementBasis,
    StatementStatus,
    UnitScale,
)


class FinancialLineItemCreate(BaseModel):
    """Input line item for a financial statement."""

    metric_code: MetricCode
    reported_label: str = Field(min_length=1, max_length=255)
    amount: Decimal | None = Field(default=None, max_digits=20, decimal_places=4)
    is_missing: bool = False
    is_derived: bool = False
    derivation_formula: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_missing_vs_amount(self) -> "FinancialLineItemCreate":
        if self.is_missing and self.amount is not None:
            raise ValueError("amount must be null when is_missing is true")
        if not self.is_missing and self.amount is None:
            raise ValueError(
                "amount is required when is_missing is false; "
                "use is_missing=true to represent missing data"
            )
        if self.is_derived and not self.derivation_formula:
            raise ValueError("derivation_formula is required when is_derived is true")
        return self


class FinancialLineItemRead(BaseModel):
    """Persisted financial line item response."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    metric_code: MetricCode
    reported_label: str
    amount: Decimal | None
    is_missing: bool
    is_derived: bool
    derivation_formula: str | None
    notes: str | None


class FinancialStatementCreate(BaseModel):
    """Payload to ingest a financial statement with standardised line items."""

    period_start: date
    period_end: date
    fiscal_year_label: str = Field(min_length=1, max_length=32)
    statement_basis: StatementBasis
    currency: str = Field(min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$")
    unit_scale: UnitScale
    source_type: SourceType
    source_reference: str | None = Field(default=None, max_length=255)
    status: StatementStatus = StatementStatus.FINAL
    revision: int = Field(default=1, ge=1)
    line_items: list[FinancialLineItemCreate] = Field(min_length=1, max_length=100)

    @field_validator("currency")
    @classmethod
    def uppercase_currency(cls, v: str) -> str:
        return v.upper()

    @model_validator(mode="after")
    def validate_dates_and_unique_metrics(self) -> "FinancialStatementCreate":
        if self.period_end < self.period_start:
            raise ValueError("period_end must be on or after period_start")
        seen: set[MetricCode] = set()
        for item in self.line_items:
            if item.metric_code in seen:
                raise ValueError(f"Duplicate metric_code '{item.metric_code}' in statement")
            seen.add(item.metric_code)
        return self


class FinancialStatementSummary(BaseModel):
    """Header-only representation of a financial statement for list views."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    borrower_id: uuid.UUID
    period_start: date
    period_end: date
    fiscal_year_label: str
    statement_basis: StatementBasis
    currency: str
    unit_scale: UnitScale
    source_type: SourceType
    source_reference: str | None
    status: StatementStatus
    revision: int
    created_at: datetime
    updated_at: datetime


class FinancialStatementRead(FinancialStatementSummary):
    """Full financial statement including line items."""

    line_items: list[FinancialLineItemRead]
