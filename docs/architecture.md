# CreditLens Architecture

CreditLens follows a **modular monolith** architecture with strict separation between HTTP transport, persistence, and pure financial domain logic.

```mermaid
flowchart TD
    Client["HTTP Client"] --> API["FastAPI Routers (/api/v1)"]
    API --> AppSvc["Application / Use-Case Services"]
    AppSvc --> Domain["Pure Domain Services (Decimal, no DB/HTTP)"]
    Domain --> FM["financial_metrics"]
    Domain --> SC["scorecard"]
    Domain --> EL["expected_loss"]
    Domain --> ST["stress_testing"]
    Domain --> PA["portfolio_analytics"]
    AppSvc --> Repo["Repositories / SQLAlchemy 2.x"]
    Repo --> DB[("PostgreSQL 16+")]
```

## Directory Responsibilities

- `app/api/`: FastAPI routers, dependency wiring, request/response handling.
- `app/core/`: Settings (`pydantic-settings`), structured JSON logging, exception mapping.
- `app/db/`: SQLAlchemy 2.x declarative base, engine/session management, ORM models.
- `app/domain/`: Pure domain entities, enums, and value objects.
- `app/services/`: Pure financial computation, scorecard, expected loss, stress testing, and portfolio analytics.
- `app/repositories/`: Parameterized database access and transaction boundaries.
- `app/schemas/`: Pydantic v2 request/response contracts.
- `app/ml/`: Optional experimental PD logistic regression research pipeline.

