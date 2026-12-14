"""Scorecard version and credit assessment ORM models."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now

if TYPE_CHECKING:
    from app.db.models.borrower import Borrower

JSONType = JSON().with_variant(JSONB(), "postgresql")


class ScorecardVersion(Base):
    """Versioned scorecard configuration."""

    __tablename__ = "scorecard_versions"
    __table_args__ = (UniqueConstraint("version_name", name="uq_scorecard_version_name"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    version_name: Mapped[str] = mapped_column(String(64), nullable=False)
    configuration: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class CreditAssessment(Base):
    """Persisted, reproducible credit assessment output."""

    __tablename__ = "credit_assessments"
    __table_args__ = (
        Index("ix_credit_assessments_borrower_date", "borrower_id", "assessment_date"),
        UniqueConstraint("idempotency_key", name="uq_credit_assessments_idempotency_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    borrower_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("borrowers.id", ondelete="CASCADE"), nullable=False
    )
    statement_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("financial_statements.id", ondelete="RESTRICT"),
        nullable=False,
    )
    prior_statement_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("financial_statements.id", ondelete="SET NULL"),
        nullable=True,
    )
    scorecard_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("scorecard_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    total_score: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    risk_band: Mapped[str] = mapped_column(String(32), nullable=False)
    component_scores: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    assumptions: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    warnings: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    request_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    assessment_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    borrower: Mapped["Borrower"] = relationship(back_populates="assessments")
    metrics: Mapped[list["AssessmentMetric"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )
    reasons: Mapped[list["AssessmentReason"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )


class AssessmentMetric(Base):
    """Persisted computed metric snapshot for an assessment."""

    __tablename__ = "assessment_metrics"
    __table_args__ = (Index("ix_assessment_metrics_assessment_id", "assessment_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("credit_assessments.id", ondelete="CASCADE"),
        nullable=False,
    )
    metric_code: Mapped[str] = mapped_column(String(64), nullable=False)
    metric_value: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    calculation_status: Mapped[str] = mapped_column(String(32), nullable=False)
    formula_description: Mapped[str] = mapped_column(Text, nullable=False)
    warnings: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)

    assessment: Mapped["CreditAssessment"] = relationship(back_populates="metrics")


class AssessmentReason(Base):
    """Explainability reason code attached to an assessment."""

    __tablename__ = "assessment_reasons"
    __table_args__ = (Index("ix_assessment_reasons_assessment_id", "assessment_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("credit_assessments.id", ondelete="CASCADE"),
        nullable=False,
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    impact: Mapped[str] = mapped_column(String(32), nullable=False)
    contribution: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)

    assessment: Mapped["CreditAssessment"] = relationship(back_populates="reasons")
