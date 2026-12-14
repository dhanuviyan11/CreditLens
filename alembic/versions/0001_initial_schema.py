"""Initial CreditLens database schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-14 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONB_OR_JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "borrowers",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("legal_name", sa.String(length=255), nullable=False),
        sa.Column("industry_code", sa.String(length=64), nullable=False),
        sa.Column("country_code", sa.String(length=2), nullable=False),
        sa.Column("base_currency", sa.String(length=3), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_borrowers_industry_code", "borrowers", ["industry_code"])
    op.create_index("ix_borrowers_legal_name", "borrowers", ["legal_name"])

    op.create_table(
        "financial_statements",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "borrower_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("borrowers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("fiscal_year_label", sa.String(length=32), nullable=False),
        sa.Column("statement_basis", sa.String(length=32), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("unit_scale", sa.String(length=32), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("source_reference", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="final"),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("period_end >= period_start", name="ck_statement_period_valid"),
        sa.UniqueConstraint(
            "borrower_id",
            "period_start",
            "period_end",
            "statement_basis",
            "revision",
            name="uq_statement_borrower_period_basis_rev",
        ),
    )
    op.create_index(
        "ix_financial_statements_borrower_period",
        "financial_statements",
        ["borrower_id", "period_end"],
    )

    op.create_table(
        "financial_line_items",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "statement_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("financial_statements.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("metric_code", sa.String(length=64), nullable=False),
        sa.Column("reported_label", sa.String(length=255), nullable=False),
        sa.Column("amount", sa.Numeric(precision=20, scale=4), nullable=True),
        sa.Column("is_missing", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_derived", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("derivation_formula", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("statement_id", "metric_code", name="uq_line_item_statement_metric"),
        sa.CheckConstraint(
            "(is_missing = true AND amount IS NULL) OR (is_missing = false AND amount IS NOT NULL)",
            name="ck_line_item_missing_amount",
        ),
    )
    op.create_index(
        "ix_financial_line_items_statement_id", "financial_line_items", ["statement_id"]
    )

    op.create_table(
        "loan_facilities",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "borrower_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("borrowers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("facility_type", sa.String(length=64), nullable=False),
        sa.Column("committed_amount", sa.Numeric(precision=20, scale=4), nullable=False),
        sa.Column("drawn_amount", sa.Numeric(precision=20, scale=4), nullable=False),
        sa.Column("undrawn_commitment", sa.Numeric(precision=20, scale=4), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("interest_rate", sa.Numeric(precision=8, scale=6), nullable=True),
        sa.Column("maturity_date", sa.Date(), nullable=True),
        sa.Column(
            "conversion_factor",
            sa.Numeric(precision=5, scale=4),
            nullable=False,
            server_default="0.5000",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("committed_amount >= 0", name="ck_facility_committed_nonneg"),
        sa.CheckConstraint("drawn_amount >= 0", name="ck_facility_drawn_nonneg"),
        sa.CheckConstraint("undrawn_commitment >= 0", name="ck_facility_undrawn_nonneg"),
        sa.CheckConstraint(
            "conversion_factor >= 0 AND conversion_factor <= 1",
            name="ck_facility_ccf_range",
        ),
    )
    op.create_index("ix_loan_facilities_borrower_id", "loan_facilities", ["borrower_id"])

    op.create_table(
        "scorecard_versions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("version_name", sa.String(length=64), nullable=False),
        sa.Column("configuration", JSONB_OR_JSON, nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("version_name", name="uq_scorecard_version_name"),
    )

    op.create_table(
        "credit_assessments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "borrower_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("borrowers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "statement_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("financial_statements.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "prior_statement_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("financial_statements.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "scorecard_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("scorecard_versions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("total_score", sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column("risk_band", sa.String(length=32), nullable=False),
        sa.Column("component_scores", JSONB_OR_JSON, nullable=False),
        sa.Column("assumptions", JSONB_OR_JSON, nullable=False),
        sa.Column("warnings", JSONB_OR_JSON, nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("request_hash", sa.String(length=64), nullable=True),
        sa.Column("assessment_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("idempotency_key", name="uq_credit_assessments_idempotency_key"),
    )
    op.create_index(
        "ix_credit_assessments_borrower_date",
        "credit_assessments",
        ["borrower_id", "assessment_date"],
    )

    op.create_table(
        "assessment_metrics",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "assessment_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("credit_assessments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("metric_code", sa.String(length=64), nullable=False),
        sa.Column("metric_value", sa.Numeric(precision=20, scale=6), nullable=True),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("calculation_status", sa.String(length=32), nullable=False),
        sa.Column("formula_description", sa.Text(), nullable=False),
        sa.Column("warnings", JSONB_OR_JSON, nullable=False),
    )
    op.create_index("ix_assessment_metrics_assessment_id", "assessment_metrics", ["assessment_id"])

    op.create_table(
        "assessment_reasons",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "assessment_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("credit_assessments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("reason_code", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("impact", sa.String(length=32), nullable=False),
        sa.Column("contribution", sa.Numeric(precision=8, scale=2), nullable=True),
    )
    op.create_index("ix_assessment_reasons_assessment_id", "assessment_reasons", ["assessment_id"])

    op.create_table(
        "stress_scenarios",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("configuration", JSONB_OR_JSON, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("name", name="uq_stress_scenario_name"),
    )

    op.create_table(
        "stress_test_results",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "assessment_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("credit_assessments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "scenario_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("stress_scenarios.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("baseline_metrics", JSONB_OR_JSON, nullable=False),
        sa.Column("stressed_metrics", JSONB_OR_JSON, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_stress_test_results_assessment_id", "stress_test_results", ["assessment_id"]
    )

    op.create_table(
        "audit_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("actor", sa.String(length=128), nullable=False, server_default="system"),
        sa.Column("before_state", JSONB_OR_JSON, nullable=True),
        sa.Column("after_state", JSONB_OR_JSON, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_events_entity", "audit_events", ["entity_type", "entity_id"])


def downgrade() -> None:
    op.drop_index("ix_audit_events_entity", table_name="audit_events")
    op.drop_table("audit_events")
    op.drop_index("ix_stress_test_results_assessment_id", table_name="stress_test_results")
    op.drop_table("stress_test_results")
    op.drop_table("stress_scenarios")
    op.drop_index("ix_assessment_reasons_assessment_id", table_name="assessment_reasons")
    op.drop_table("assessment_reasons")
    op.drop_index("ix_assessment_metrics_assessment_id", table_name="assessment_metrics")
    op.drop_table("assessment_metrics")
    op.drop_index("ix_credit_assessments_borrower_date", table_name="credit_assessments")
    op.drop_table("credit_assessments")
    op.drop_table("scorecard_versions")
    op.drop_index("ix_loan_facilities_borrower_id", table_name="loan_facilities")
    op.drop_table("loan_facilities")
    op.drop_index("ix_financial_line_items_statement_id", table_name="financial_line_items")
    op.drop_table("financial_line_items")
    op.drop_index("ix_financial_statements_borrower_period", table_name="financial_statements")
    op.drop_table("financial_statements")
    op.drop_index("ix_borrowers_legal_name", table_name="borrowers")
    op.drop_index("ix_borrowers_industry_code", table_name="borrowers")
    op.drop_table("borrowers")
