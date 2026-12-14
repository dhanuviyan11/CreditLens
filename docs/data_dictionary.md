# Data Dictionary

All tables use UUID primary keys and UTC timestamps (`TIMESTAMPTZ` in PostgreSQL).

## Core Tables

### `borrowers`
- `id` (UUID, PK): Unique borrower identifier.
- `legal_name` (VARCHAR 255): Borrower legal name.
- `industry_code` (VARCHAR 64, indexed): Controlled `IndustryCode` enum.
- `country_code` (VARCHAR 2): ISO 3166-1 alpha-2 code.
- `base_currency` (VARCHAR 3): ISO 4217 currency code.
- `is_synthetic` (BOOLEAN): Explicit flag identifying synthetic demo borrowers.
- `created_at`, `updated_at` (TIMESTAMPTZ).

### `financial_statements`
- `id` (UUID, PK)
- `borrower_id` (UUID, FK -> `borrowers.id`)
- `period_start`, `period_end` (DATE; check `period_end >= period_start`)
- `fiscal_year_label` (VARCHAR 32)
- `statement_basis` (VARCHAR 32): `standalone` or `consolidated`
- `currency` (VARCHAR 3), `unit_scale` (VARCHAR 32): `units`, `thousands`, `millions`, `crores`
- `source_type` (VARCHAR 32): `synthetic`, `manual`, `import`
- `source_reference` (VARCHAR 255, nullable)
- `status` (VARCHAR 32), `revision` (INTEGER)
- Unique constraint on `(borrower_id, period_start, period_end, statement_basis, revision)`.

### `financial_line_items`
- `id` (UUID, PK)
- `statement_id` (UUID, FK -> `financial_statements.id`)
- `metric_code` (VARCHAR 64): Controlled `MetricCode` catalogue.
- `reported_label` (VARCHAR 255)
- `amount` (NUMERIC(20, 4), nullable)
- `is_missing` (BOOLEAN): Enforced check `(is_missing = true AND amount IS NULL) OR (is_missing = false AND amount IS NOT NULL)`.
- `is_derived` (BOOLEAN), `derivation_formula` (TEXT, nullable), `notes` (TEXT, nullable).

### `loan_facilities`
- `id` (UUID, PK), `borrower_id` (UUID, FK -> `borrowers.id`)
- `facility_type` (VARCHAR 64)
- `committed_amount`, `drawn_amount`, `undrawn_commitment` (NUMERIC(20, 4), non-negative)
- `currency` (VARCHAR 3), `interest_rate` (NUMERIC(8, 6), nullable), `maturity_date` (DATE, nullable)
- `conversion_factor` (NUMERIC(5, 4), `[0, 1]`, default `0.5000`).

### `scorecard_versions`
- `id` (UUID, PK), `version_name` (VARCHAR 64, unique), `configuration` (JSONB), `is_active` (BOOLEAN), `created_at`.

### `credit_assessments`, `assessment_metrics`, `assessment_reasons`
- Immutable assessment snapshots linking `borrower_id`, `statement_id`, `prior_statement_id`, `scorecard_version_id`, `idempotency_key` (unique), `request_hash`, `total_score`, `risk_band`, `component_scores`, `assumptions`, `warnings`, computed metrics, and explainability reason codes.

### `stress_scenarios` & `stress_test_results`
- Stores scenario configuration (`JSONB`) and baseline vs. stressed metric/scorecard comparisons (`JSONB`).

### `audit_events`
- Immutable audit log (`entity_type`, `entity_id`, `action`, `actor`, `before_state`, `after_state`, `created_at`).

