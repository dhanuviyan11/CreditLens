"""Pydantic schemas for portfolio analytics endpoints."""

from decimal import Decimal

from pydantic import BaseModel


class CurrencyExposureRead(BaseModel):
    """Exposure totals for a single currency."""

    currency: str
    facility_count: int
    total_committed: Decimal
    total_drawn: Decimal
    total_undrawn: Decimal
    total_ead: Decimal


class PortfolioExposureResponse(BaseModel):
    """Response for GET /api/v1/portfolio/exposure."""

    currencies: list[CurrencyExposureRead]
    note: str


class ConcentrationBucketRead(BaseModel):
    """Descriptive concentration bucket."""

    key: str
    label: str
    currency: str
    drawn_amount: Decimal
    committed_amount: Decimal
    ead_amount: Decimal
    drawn_share_pct: Decimal
    committed_share_pct: Decimal


class PortfolioConcentrationResponse(BaseModel):
    """Response for GET /api/v1/portfolio/concentration."""

    by_industry: list[ConcentrationBucketRead]
    top_borrowers: list[ConcentrationBucketRead]
    note: str


class CurrencyExpectedLossRead(BaseModel):
    """Expected loss summary for a currency."""

    currency: str
    covered_facilities: int
    missing_risk_data_facilities: int
    covered_ead: Decimal
    uncovered_ead: Decimal
    total_expected_loss: Decimal | None
    warnings: list[str]


class PortfolioExpectedLossResponse(BaseModel):
    """Response for GET /api/v1/portfolio/expected-loss."""

    horizon: str
    methodology_note: str
    currencies: list[CurrencyExpectedLossRead]
