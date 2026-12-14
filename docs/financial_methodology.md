# Financial Methodology

> **Disclaimer:** All formulas, illustrative scorecard weights, risk bands, and simplified expected loss calculations are for educational simulation only and do **not** represent regulatory compliance (Basel, IFRS 9, Ind AS 109) or real-world bank underwriting policy.

## 1. Standardised Financial Metrics

All monetary and ratio calculations use Python `Decimal` arithmetic. Missing inputs are never silently coerced to zero.

| Metric | Formula | Unit | Edge-Case Handling |
| :--- | :--- | :--- | :--- |
| `current_ratio` | `current_assets / current_liabilities` | `x` | `not_calculable` if `current_liabilities == 0` |
| `quick_ratio` | `(current_assets - inventories) / current_liabilities` | `x` | `not_calculable` if `current_liabilities == 0` |
| `debt_to_equity` | `(short_term_borrowings + long_term_borrowings) / total_equity` | `x` | `not_meaningful` if `total_equity < 0`; `not_calculable` if `0` |
| `net_debt` | `(short_term_borrowings + long_term_borrowings) - cash_and_equivalents` | `currency` | `missing_input` if any component missing |
| `interest_coverage` | `ebit / finance_cost` | `x` | Flagged that `finance_cost` may include non-interest fees |
| `ebitda_margin` | `(ebitda / revenue) * 100` | `%` | Derives `ebit + depreciation_amortisation` if `ebitda` missing (flagged) |
| `ebit_margin` | `(ebit / revenue) * 100` | `%` | `not_calculable` if `revenue == 0` |
| `net_profit_margin` | `(profit_after_tax / revenue) * 100` | `%` | `not_calculable` if `revenue == 0` |
| `revenue_growth` | `((current_revenue - prior_revenue) / prior_revenue) * 100` | `%` | Blocked (`not_meaningful`) on currency/scale/period-length mismatch |
| `ebitda_growth` | `((current_ebitda - prior_ebitda) / prior_ebitda) * 100` | `%` | `not_meaningful` if `prior_ebitda < 0` |
| `ocf_to_total_debt` | `operating_cash_flow / total_debt` | `x` | Negative OCF preserved with warning |
| `dscr` | `operating_cash_flow / (principal_due + interest_due)` | `x` | Falls back to `ebitda` proxy **only** with explicit proxy warning if OCF missing |
| `free_cash_flow` | `operating_cash_flow - abs(capital_expenditure)` | `currency` | Negative capex normalised to positive outflow with warning |

## 2. Illustrative Rule-Based Scorecard (`illustrative-v1.0.0`)

- **Liquidity (15%)**: `current_ratio`, `quick_ratio`
- **Leverage (25%)**: `debt_to_equity` (negative equity scores `0.00`)
- **Profitability (20%)**: `ebitda_margin`, `net_profit_margin`
- **Debt Servicing (25%)**: `interest_coverage`, `dscr`
- **Cash Flow Quality (15%)**: `ocf_to_total_debt`, `free_cash_flow`

If any component has zero calculable metrics, the assessment is marked `incomplete` with `total_score = null` and `risk_band = INCOMPLETE`.

## 3. Simplified Expected Loss (EL)

- $\text{EAD} = \text{Drawn Amount} + (\text{CCF} \times \text{Undrawn Commitment})$
- $\text{EL} = \text{PD} \times \text{LGD} \times \text{EAD}$ (1-year illustrative horizon)
- Missing `PD` or `LGD` is never coerced to zero; uncovered facilities are reported separately.

## 4. Stress Testing Flow-Through

1. Clones `FinancialStatementInput` without mutating persisted statements.
2. Applies `revenue_shock_pct` to `revenue` and `operating_cost_shock_pct` to `cost_of_goods_sold` / `operating_expenses` (or implied `revenue - ebitda` with warning).
3. Applies `interest_rate_shock_bps` to total borrowings, increasing `finance_cost` and `interest_due`.
4. Applies `receivables_delay_days` as an OCF drag `-revenue * (days / 365)`.
5. Recomputes all 13 metrics and scorecard on the stressed copy.

