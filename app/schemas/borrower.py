"""Pydantic schemas for borrowers."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.enums import IndustryCode


class BorrowerCreate(BaseModel):
    """Payload to register a corporate borrower."""

    legal_name: str = Field(min_length=1, max_length=255)
    industry_code: IndustryCode
    country_code: str = Field(min_length=2, max_length=2, pattern=r"^[A-Za-z]{2}$")
    base_currency: str = Field(min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$")
    is_synthetic: bool = False

    @field_validator("legal_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("legal_name cannot be blank")
        return cleaned

    @field_validator("country_code", "base_currency")
    @classmethod
    def uppercase_iso(cls, v: str) -> str:
        return v.upper()


class BorrowerRead(BaseModel):
    """Borrower response representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    legal_name: str
    industry_code: IndustryCode
    country_code: str
    base_currency: str
    is_synthetic: bool
    created_at: datetime
    updated_at: datetime
