# CreditLens: Complete Fundamentals Guide

This guide explains **everything in CreditLens from first principles**—both the **credit risk & finance fundamentals** and the **software engineering architecture**.

> **Reminder:** CreditLens is an educational simulation. All weights, thresholds, risk bands, and synthetic borrower profiles are illustrative only and do not represent any real bank's credit policy or regulatory standard.

---

## Part 1: Corporate Credit Risk Fundamentals

When a bank considers lending money to a company (a **borrower**), a credit analyst answers four core questions:

1. **Can the company pay its short-term bills?** *(Liquidity)*
2. **How much debt does it already carry compared to its own capital?** *(Leverage)*
3. **Does its core business actually make money?** *(Profitability)*
4. **Does it generate enough cash/profit to pay interest and loan instalments?** *(Debt Servicing & Cash Flow Quality)*

### 1.1 Financial Statements & Line Items

Companies report their finances in three linked statements over a **reporting period** (e.g. `FY2025`, `2024-04-01` to `2025-03-31`):
- **Income Statement (P&L)**: Revenue, operating costs, EBITDA, EBIT, finance cost, tax, profit after tax (PAT).
- **Balance Sheet**: Snapshot of Assets = Liabilities + Equity at period end (`current_assets`, `inventories`, `cash_and_equivalents`, `current_liabilities`, `short_term_borrowings`, `long_term_borrowings`, `total_equity`).
- **Cash Flow Statement**: Actual cash moving in and out (`operating_cash_flow`, `capital_expenditure`).

**Why CreditLens separates `missing`, `zero`, and `derived`:**
- In real credit analysis, **"not reported" (`is_missing = true`) is completely different from `0`**. Treating missing debt or missing inventory as `0` would artificially inflate a borrower's score.
- CreditLens enforces this at both the API schema level ([financial_statement.py](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/app/schemas/financial_statement.py)) and the database level (`ck_line_item_missing_amount` in [financial_statement.py](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/app/db/models/financial_statement.py)).

---

### 1.2 The 13 Financial Metrics Explained

Implemented in [financial_metrics.py](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/app/services/financial_metrics.py):

1. **Current Ratio** = $\frac{\text{Current Assets}}{\text{Current Liabilities}}$ (`x`)  
   *Measures short-term liquidity.* Above `1.5x–2.0x` generally indicates comfortable short-term coverage.
2. **Quick Ratio** = $\frac{\text{Current Assets} - \text{Inventories}}{\text{Current Liabilities}}$ (`x`)  
   *Stricter liquidity test* that excludes inventory (since inventory can be slow to convert to cash).
3. **Debt-to-Equity** = $\frac{\text{Short-Term Borrowings} + \text{Long-Term Borrowings}}{\text{Total Equity}}$ (`x`)  
   *Measures financial leverage.* Higher means more debt relative to shareholder capital. If `total_equity < 0`, the ratio is flagged `not_meaningful` (negative equity is a severe distress signal).
4. **Net Debt** = $\text{Total Borrowings} - \text{Cash \& Equivalents}$ (`currency`)  
   *Debt remaining if all cash were used to pay down debt immediately.*
5. **Interest Coverage** = $\frac{\text{EBIT}}{\text{Finance Cost}}$ (`x`)  
   *How many times operating profit covers financing costs.* Below `1.0x` means operating profit doesn't even cover interest.
6. **EBITDA Margin** = $\frac{\text{EBITDA}}{\text{Revenue}} \times 100$ (`%`)  
   *Operating cash-proxy profitability before depreciation, amortisation, interest, and tax.* If `ebitda` is not reported, CreditLens derives `EBIT + D&A` and flags it.
7. **EBIT Margin** = $\frac{\text{EBIT}}{\text{Revenue}} \times 100$ (`%`)  
   *Core operating profitability after depreciation & amortisation.*
8. **Net Profit Margin** = $\frac{\text{Profit After Tax}}{\text{Revenue}} \times 100$ (`%`)  
   *Bottom-line profitability after all costs, interest, and taxes.*
9. **Revenue Growth** = $\frac{\text{Current Revenue} - \text{Prior Revenue}}{\text{Prior Revenue}} \times 100$ (`%`)  
   *Requires a comparable prior-period statement* (same currency, same unit scale, and similar period length—CreditLens blocks comparing an annual statement to a quarterly one).
10. **EBITDA Growth** = $\frac{\text{Current EBITDA} - \text{Prior EBITDA}}{\text{Prior EBITDA}} \times 100$ (`%`)  
    *Flagged `not_meaningful` if prior EBITDA was negative.*
11. **OCF to Total Debt** = $\frac{\text{Operating Cash Flow}}{\text{Total Borrowings}}$ (`x`)  
    *Measures how quickly actual operating cash flow could repay total debt.*
12. **DSCR (Debt Service Coverage Ratio)** = $\frac{\text{CFADS}}{\text{Principal Due} + \text{Interest Due}}$ (`x`)  
    *Measures whether cash flow covers scheduled principal + interest repayments.* CreditLens uses `operating_cash_flow` as CFADS and only falls back to `ebitda` with an explicit proxy warning if OCF is missing.
13. **Free Cash Flow (FCF)** = $\text{Operating Cash Flow} - |\text{Capital Expenditure}|$ (`currency`)  
    *Cash left over after maintaining/expanding physical assets.* Negative capex reporting conventions are normalised and flagged.

---

### 1.3 Credit Scorecard vs. Probability of Default (PD)

- **Credit Scorecard** ([scorecard.py](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/app/services/scorecard.py)):  
  A **deterministic, rule-based** weighted score from `0` to `100` across 5 pillars:
  - Liquidity (`15%`)
  - Leverage (`25%`)
  - Profitability (`20%`)
  - Debt Servicing (`25%`)
  - Cash Flow Quality (`15%`)  
  It produces an illustrative **Risk Band** (`LOW`, `MODERATE`, `ELEVATED`, `HIGH`, `CRITICAL`, or `INCOMPLETE`) and **Reason Codes** explaining *why* the borrower received that score. **A scorecard score is not a probability of default.**
- **Experimental PD Model** ([pd_model.py](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/app/ml/pd_model.py)):  
  A statistical **Logistic Regression** pipeline trained on a clearly labelled synthetic dataset to demonstrate ML mechanics (time-aware train/test split, no data leakage, ROC-AUC, PR-AUC, Brier score, confusion matrix, and calibration bins).

---

### 1.4 Exposure, LGD, and Expected Loss (EL)

Implemented in [expected_loss.py](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/app/services/expected_loss.py) and [portfolio_analytics.py](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/app/services/portfolio_analytics.py):

- **Committed Amount**: Total credit limit approved for the borrower.
- **Drawn Amount**: Money currently borrowed.
- **Undrawn Commitment**: Remaining unused credit line (`Committed - Drawn`).
- **EAD (Exposure at Default)**: How much we expect the borrower to owe if they default:
  $$\text{EAD} = \text{Drawn} + (\text{CCF} \times \text{Undrawn})$$
  where **CCF** (Credit Conversion Factor, e.g. `0.50`) estimates what fraction of the unused limit would be drawn before default.
- **LGD (Loss Given Default)**: Fraction of EAD lost if default occurs (after collateral/recoveries), in `[0, 1]`.
- **PD (Probability of Default)**: Likelihood of default over a 1-year horizon, in `[0, 1]`.
- **Simplified 1-Year Expected Loss**:
  $$\text{EL} = \text{PD} \times \text{LGD} \times \text{EAD}$$
  *(Note: Real banks use multi-year discounted cash flows and macroeconomic staging under IFRS 9 / Ind AS 109; CreditLens's formula is an educational 1-year simplification.)*

---

### 1.5 Stress Testing

Implemented in [stress_testing.py](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/app/services/stress_testing.py):

Stress testing answers **"What happens to this borrower's ratios and score in a downturn?"** without altering their historical accounting records:
1. Clones the borrower's `FinancialStatementInput` in memory.
2. Applies shocks:
   - **Revenue Shock (`%`)** → reduces/increases `revenue` and flows into `EBITDA`, `EBIT`, `PAT`, `OCF`.
   - **Operating Cost Shock (`%`)** → increases/decreases `COGS`/`OpEx` (or implied `revenue - EBITDA`).
   - **Interest Rate Shock (`bps`, where `100 bps = 1%`)** → increases `finance_cost` and `interest_due` based on `Total Debt × (bps / 10,000)`.
   - **Receivables Delay (`days`)** → models working-capital cash drag on `OCF` (`-Revenue × days / 365`).
3. Recomputes all 13 metrics and the scorecard on the stressed copy and stores a side-by-side comparison.

---

## Part 2: Software Architecture & Codebase Map

CreditLens is built as a **Modular Monolith** with strict separation of concerns:

```text
Browser UI (app/static/) ──► FastAPI Routers (app/api/v1/)
                                     │
                                     ▼
                           Repositories (app/repositories/)
                             │                 │
                             ▼                 ▼
                  Pure Domain Services     PostgreSQL ORM
                  (app/services/,          (app/db/models/)
                   Decimal, no DB/HTTP)
```

### Layer-by-Layer Breakdown

| Layer | Directory | Responsibility |
| :--- | :--- | :--- |
| **Frontend UI** | [app/static/](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/app/static/index.html) | Zero-build HTML/CSS/JS dashboard served at `/` |
| **API / Transport** | [app/api/v1/](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/app/api/router.py) | HTTP routing, query params, headers (`Idempotency-Key`), status codes |
| **Schemas** | [app/schemas/](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/app/schemas/borrower.py) | Pydantic v2 request/response validation (ISO codes, dates, `Decimal` precision) |
| **Core / Infra** | [app/core/](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/app/core/config.py) | Typed `.env` settings, structured JSON logging, global error envelopes |
| **Pure Domain** | [app/domain/](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/app/domain/enums.py) & [app/services/](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/app/services/financial_metrics.py) | Pure Python + `Decimal` financial math, scorecard, EL, stress testing, portfolio aggregation |
| **Persistence** | [app/db/](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/app/db/session.py) & [app/repositories/](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/app/repositories/assessment_repo.py) | SQLAlchemy 2.x models, parameterized queries, transactions, audit events |
| **Migrations** | [alembic/](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/alembic/versions/0001_initial_schema.py) | Versioned PostgreSQL schema migrations |
| **Seeding & Demo** | [scripts/](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/scripts/seed_demo.py) | Deterministic UUIDv5 seeder for 30 synthetic borrowers + edge cases |
| **Tests** | [tests/](file:///c:/Users/Admin/OneDrive/Desktop/Astronaut/credit-risk/tests/conftest.py) | 36 unit, API, and integration tests (`pytest`) |

### Key Engineering Patterns Used

1. **`Decimal` Everywhere for Money & Ratios**: Floating point (`0.1 + 0.2 = 0.30000000000000004`) introduces rounding drift. CreditLens uses Python `Decimal` and PostgreSQL `NUMERIC(20, 4)` everywhere except inside `scikit-learn`.
2. **Idempotent Assessments**: Sending `POST /api/v1/borrowers/{id}/assessments` with an `Idempotency-Key` header computes a SHA-256 `request_hash`. Replaying the same key + payload returns the existing assessment instead of creating duplicates; reusing the key with a different payload returns `409 Conflict`.
3. **Immutable Audit Trail**: Every borrower, statement, facility, assessment, and stress test creation writes a row to `audit_events` inside the same database transaction.
4. **Deterministic Seeding**: `scripts/seed_demo.py` uses `uuid.uuid5` and `random.Random(42)` so running it multiple times never duplicates records.

