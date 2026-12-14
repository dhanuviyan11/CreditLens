# API Examples

All endpoints are prefixed with `/api/v1` (except `/health` and `/ready`). Interactive OpenAPI docs are available at `/docs`.

## 1. Create a Borrower
`POST /api/v1/borrowers`
```json
{
  "legal_name": "Meridian Synthetic Tech Ltd",
  "industry_code": "IT_SERVICES",
  "country_code": "IN",
  "base_currency": "INR",
  "is_synthetic": true
}
```

## 2. Ingest a Financial Statement
`POST /api/v1/borrowers/{borrower_id}/statements`
```json
{
  "period_start": "2024-04-01",
  "period_end": "2025-03-31",
  "fiscal_year_label": "FY2025",
  "statement_basis": "standalone",
  "currency": "INR",
  "unit_scale": "crores",
  "source_type": "synthetic",
  "line_items": [
    {"metric_code": "revenue", "reported_label": "Revenue", "amount": "1000.0000", "is_missing": false},
    {"metric_code": "other_income", "reported_label": "Other Income", "amount": null, "is_missing": true}
  ]
}
```

## 3. Run a Credit Assessment (Idempotent)
`POST /api/v1/borrowers/{borrower_id}/assessments`  
Header: `Idempotency-Key: assess-2025-001`
```json
{
  "statement_id": "<statement-uuid>",
  "prior_statement_id": "<prior-statement-uuid>"
}
```

## 4. Run a Stress Test
`POST /api/v1/assessments/{assessment_id}/stress-tests`
```json
{
  "scenario_name": "downside_20pct",
  "description": "-20% revenue and +250bps rate shock",
  "revenue_shock_pct": "-20",
  "operating_cost_shock_pct": "5",
  "interest_rate_shock_bps": "250",
  "receivables_delay_days": 15
}
```

## 5. Portfolio Analytics
- `GET /api/v1/portfolio/exposure`
- `GET /api/v1/portfolio/concentration?top_n=5`
- `GET /api/v1/portfolio/expected-loss?illustrative_lgd=0.45&use_illustrative_band_pd=true`

