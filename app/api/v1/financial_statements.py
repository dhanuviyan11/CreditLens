"""Financial statement endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.db.session import get_db
from app.repositories.borrower_repo import BorrowerRepository
from app.repositories.statement_repo import StatementRepository
from app.schemas.common import PaginatedResponse
from app.schemas.financial_statement import (
    FinancialStatementCreate,
    FinancialStatementRead,
    FinancialStatementSummary,
)

router = APIRouter(tags=["financial-statements"])
settings = get_settings()


@router.post(
    "/borrowers/{borrower_id}/statements",
    response_model=FinancialStatementRead,
    status_code=status.HTTP_201_CREATED,
)
def create_financial_statement(
    borrower_id: uuid.UUID,
    payload: FinancialStatementCreate,
    db: Session = Depends(get_db),
) -> FinancialStatementRead:
    """Ingest a financial statement and its standardised line items for a borrower."""
    borrower_repo = BorrowerRepository(db)
    if not borrower_repo.get_by_id(borrower_id):
        raise NotFoundError("Borrower", borrower_id)

    stmt_repo = StatementRepository(db)
    statement = stmt_repo.create(borrower_id, payload)
    return FinancialStatementRead.model_validate(statement)


@router.get(
    "/borrowers/{borrower_id}/statements",
    response_model=PaginatedResponse[FinancialStatementSummary],
)
def list_borrower_statements(
    borrower_id: uuid.UUID,
    limit: int = Query(default=settings.default_page_size, ge=1, le=settings.max_page_size),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> PaginatedResponse[FinancialStatementSummary]:
    """List financial statements for a borrower, ordered by most recent period."""
    borrower_repo = BorrowerRepository(db)
    if not borrower_repo.get_by_id(borrower_id):
        raise NotFoundError("Borrower", borrower_id)

    stmt_repo = StatementRepository(db)
    items, total = stmt_repo.list_by_borrower(borrower_id, limit=limit, offset=offset)
    return PaginatedResponse[FinancialStatementSummary](
        items=[FinancialStatementSummary.model_validate(s) for s in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/statements/{statement_id}", response_model=FinancialStatementRead)
def get_statement(
    statement_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> FinancialStatementRead:
    """Retrieve a financial statement with all its line items."""
    stmt_repo = StatementRepository(db)
    statement = stmt_repo.get_by_id(statement_id)
    if not statement:
        raise NotFoundError("FinancialStatement", statement_id)
    return FinancialStatementRead.model_validate(statement)
