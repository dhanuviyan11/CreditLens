"""Pydantic schemas for stress testing."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class StressTestRequest(BaseModel):
    """Payload to run a stress scenario against an existing credit assessment."""

    scenario_name: str = Field(min_length=1, max_length=128)
    description: str = Field(default="Custom stress scenario", max_length=1000)
    revenue_shock_pct: Decimal = Field(default=Decimal("0"), ge=-90, le=100)
    operating_cost_shock_pct: Decimal = Field(default=Decimal("0"), ge=-50, le=200)
    interest_rate_shock_bps: Decimal = Field(default=Decimal("0"), ge=-500, le=2000)
    receivables_delay_days: int = Field(default=0, ge=0, le=365)


class StressTestResultRead(BaseModel):
    """Persisted stress test comparison response."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    assessment_id: uuid.UUID
    scenario_id: uuid.UUID
    baseline_metrics: dict[str, Any]
    stressed_metrics: dict[str, Any]
    created_at: datetime
