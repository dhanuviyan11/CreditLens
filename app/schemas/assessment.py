"""Pydantic schemas for credit assessments."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.domain.enums import AssessmentStatus, CalculationStatus, ReasonImpact, RiskBand


class AssessmentCreate(BaseModel):
    """Request payload to run a credit assessment."""

    statement_id: uuid.UUID
    prior_statement_id: uuid.UUID | None = None
    scorecard_version_name: str | None = None


class AssessmentMetricRead(BaseModel):
    """Persisted metric result for an assessment."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    metric_code: str
    metric_value: Decimal | None
    unit: str
    calculation_status: CalculationStatus
    formula_description: str
    warnings: list[str]


class AssessmentReasonRead(BaseModel):
    """Persisted explainability reason for an assessment."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    category: str
    reason_code: str
    description: str
    impact: ReasonImpact
    contribution: Decimal | None


class AssessmentSummaryRead(BaseModel):
    """Summary view of an assessment for list endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    borrower_id: uuid.UUID
    statement_id: uuid.UUID
    prior_statement_id: uuid.UUID | None
    scorecard_version_id: uuid.UUID
    status: AssessmentStatus
    total_score: Decimal | None
    risk_band: RiskBand
    assessment_date: datetime
    created_at: datetime


class AssessmentRead(AssessmentSummaryRead):
    """Full reproducible credit assessment response."""

    component_scores: dict[str, Any]
    assumptions: dict[str, Any]
    warnings: list[str]
    metrics: list[AssessmentMetricRead]
    reasons: list[AssessmentReasonRead]
