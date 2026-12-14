"""Stress scenario and stress test result ORM models."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, Text, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utc_now

JSONType = JSON().with_variant(JSONB(), "postgresql")


class StressScenario(Base):
    """Configurable stress testing scenario."""

    __tablename__ = "stress_scenarios"
    __table_args__ = (UniqueConstraint("name", name="uq_stress_scenario_name"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    configuration: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class StressTestResult(Base):
    """Persisted stress test comparison against a baseline assessment."""

    __tablename__ = "stress_test_results"
    __table_args__ = (Index("ix_stress_test_results_assessment_id", "assessment_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("credit_assessments.id", ondelete="CASCADE"),
        nullable=False,
    )
    scenario_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("stress_scenarios.id", ondelete="RESTRICT"),
        nullable=False,
    )
    baseline_metrics: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    stressed_metrics: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
