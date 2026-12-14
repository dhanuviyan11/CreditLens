# CreditLens

> **Educational & Research Simulation Only**  
> CreditLens is a transparent corporate credit risk underwriting and portfolio analytics simulation. It is **not** a production bank credit decision system and makes **no** claims of regulatory compliance (Basel, IFRS 9, Ind AS 109) or validated real-world default prediction. All demo data and model labels are synthetic.

## Features

- **Borrower & Facility Registry**: Controlled industry codes, ISO country/currency validation, and loan facilities with CCF-adjusted EAD.
- **Financial Statement Ingestion**: Standardised metric catalogue preserving `missing` vs `zero` vs `derived` provenance.
- **Pure `Decimal` Financial Engine**: 13 standard liquidity, leverage, profitability, coverage, growth, and cash-flow metrics with explicit unit, formula, and edge-case status (`ok`, `missing_input`, `not_calculable`, `not_meaningful`).
- **Transparent Credit Scorecard**: Versioned, deterministic 5-component scorecard with explainability reason codes and incomplete-data handling.
- **Scenario Stress Testing**: Non-mutating baseline cloning with revenue, operating cost, interest rate (bps), and receivables delay shocks.
- **Portfolio Analytics**: Currency-grouped drawn/committed/EAD exposure, industry & top-N borrower concentration, and simplified 1-year illustrative Expected Loss (`PD * LGD * EAD`) with missing-risk-data coverage.
- **Synthetic Demo Data**: Deterministic, rerunnable seeder (`scripts/seed_demo.py`) for 30 synthetic borrowers including edge cases (negative equity, missing inputs, zero revenue, weak coverage, negative OCF).
- **Optional PD Research Module**: Time-aware logistic regression pipeline (`app/ml/pd_model.py`) clearly labelled experimental/non-production.

## Prerequisites

- Python 3.13+
- Docker Desktop / Docker Compose (for PostgreSQL 16)

## Setup & Running (Local Development)

1. Copy environment variables:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Create virtual environment and install dependencies:
   ```powershell
   python -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
3. Start PostgreSQL:
   ```powershell
   docker compose up -d postgres
   ```
4. Apply database migrations:
   ```powershell
   .venv\Scripts\alembic.exe upgrade head
   ```
5. Seed synthetic demo data (safe to rerun):
   ```powershell
   .venv\Scripts\python.exe -m scripts.seed_demo
   ```
6. Run the API server:
   ```powershell
   .venv\Scripts\uvicorn.exe app.main:app --reload
   ```
   OpenAPI docs are available at `http://localhost:8000/docs`.

## Testing & Linting

```powershell
.venv\Scripts\pytest.exe
.venv\Scripts\ruff.exe check .
.venv\Scripts\ruff.exe format --check .
```

## Documentation

- [Complete Fundamentals Guide](docs/learning_guide.md) — start here to understand the finance domain and codebase from first principles
- [Architecture](docs/architecture.md)
- [Financial Methodology](docs/financial_methodology.md)
- [Data Dictionary](docs/data_dictionary.md)
- [Assumptions & Design Choices](docs/assumptions.md)
- [API Examples](docs/api_examples.md)
