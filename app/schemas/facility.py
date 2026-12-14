"""Pydantic schemas for loan facilities."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.enums import FacilityType


class LoanFacilityCreate(BaseModel):
    """Payload to register a credit facility for a borrower."""

    facility_type: FacilityType
    committed_amount: Decimal = Field(ge=0, max_digits=20, decimal_places=4)
    drawn_amount: Decimal = Field(ge=0, max_digits=20, decimal_places=4)
    undrawn_commitment: Decimal = Field(ge=0, max_digits=20, decimal_places=4)
    currency: str = Field(min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$")
    interest_rate: Decimal | None = Field(default=None, ge=0, le=1, max_digits=8, decimal_places=6)
    maturity_date: date | None = None
    conversion_factor: Decimal = Field(
        default=Decimal("0.5000"), ge=0, le=1, max_digits=5, decimal_places=4
    )

    @field_validator("currency")
    @classmethod
    def uppercase_currency(cls, v: str) -> str:
        return v.upper()

    @model_validator(mode="after")
    def validate_drawn_and_committed(self) -> "LoanFacilityCreate":
        if self.drawn_amount > self.committed_amount:
            raise ValueError("drawn_amount cannot exceed committed_amount")
        if self.drawn_amount + self.undrawn_commitment != self.committed_amount:
            raise ValueError("drawn_amount + undrawn_commitment must equal committed_amount")
        return self


class LoanFacilityRead(BaseModel):
    """Loan facility response with computed EAD."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    borrower_id: uuid.UUID
    facility_type: FacilityType
    committed_amount: Decimal
    drawn_amount: Decimal
    undrawn_commitment: Decimal
    currency: str
    interest_rate: Decimal | None
    maturity_date: date | None
    conversion_factor: Decimal
    ead: Decimal | None = None
    created_at: datetime
    updated_at: datetime
