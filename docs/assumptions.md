# CreditLens Assumptions & Design Choices

1. **Educational Scope**: All thresholds, scorecard weights, LGD/CCF defaults, and synthetic borrower profiles are illustrative only. They do not represent any real bank's underwriting policy or regulatory standard.
2. **Monetary Precision**: All monetary amounts and persisted financial ratios use `Decimal` / PostgreSQL `NUMERIC`. Binary `float` is only used when interfacing with `scikit-learn` / `scipy` / `numpy` in the optional PD research module, with explicit conversion.
3. **Missing vs. Zero vs. Not Applicable**: Missing financial line items are explicitly tracked (`is_missing` / status) and never silently coerced to `0`.
4. **Incomplete Assessments**: If any of the 5 scorecard components has zero calculable metrics, the assessment is marked `incomplete` with `total_score = null` rather than imputing missing metrics as favourable or zero.
5. **Currency Grouping**: Portfolio exposure, concentration, and expected loss aggregates are grouped by currency rather than summed across currencies without an explicit FX conversion table.
6. **Stress Testing Flow-Through**: Revenue and operating cost shocks flow 1:1 into EBITDA/EBIT/PAT/OCF without modelling complex tax-shield cliffs; receivables delay is modelled as a linear OCF drag (`-revenue * delay_days / 365`).
7. **Local Development Auth**: Authentication is disabled by default (`AUTH_ENABLED=false`) for local development convenience and must not be deployed to production in that state.
