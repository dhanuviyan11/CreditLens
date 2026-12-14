"""Borrower endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.db.session import get_db
from app.domain.enums import IndustryCode
from app.repositories.borrower_repo import BorrowerRepository
from app.schemas.borrower import BorrowerCreate, BorrowerRead
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix="/borrowers", tags=["borrowers"])
settings = get_settings()


@router.post("", response_model=BorrowerRead, status_code=status.HTTP_201_CREATED)
def create_borrower(
    payload: BorrowerCreate,
    db: Session = Depends(get_db),
) -> BorrowerRead:
    """Register a new corporate borrower."""
    repo = BorrowerRepository(db)
    borrower = repo.create(payload)
    return BorrowerRead.model_validate(borrower)


@router.get("", response_model=PaginatedResponse[BorrowerRead])
def list_borrowers(
    limit: int = Query(default=settings.default_page_size, ge=1, le=settings.max_page_size),
    offset: int = Query(default=0, ge=0),
    industry_code: IndustryCode | None = Query(default=None),
    db: Session = Depends(get_db),
) -> PaginatedResponse[BorrowerRead]:
    """List borrowers with pagination and optional industry filter."""
    repo = BorrowerRepository(db)
    items, total = repo.list_paginated(
        limit=limit,
        offset=offset,
        industry_code=industry_code.value if industry_code else None,
    )
    return PaginatedResponse[BorrowerRead](
        items=[BorrowerRead.model_validate(b) for b in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{borrower_id}", response_model=BorrowerRead)
def get_borrower(
    borrower_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> BorrowerRead:
    """Retrieve a single borrower by ID."""
    repo = BorrowerRepository(db)
    borrower = repo.get_by_id(borrower_id)
    if not borrower:
        raise NotFoundError("Borrower", borrower_id)
    return BorrowerRead.model_validate(borrower)
