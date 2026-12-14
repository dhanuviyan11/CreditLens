"""Borrower repository."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.borrower import Borrower
from app.repositories.audit_repo import record_audit_event
from app.schemas.borrower import BorrowerCreate


class BorrowerRepository:
    """Data access for borrowers."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, payload: BorrowerCreate, actor: str = "system") -> Borrower:
        borrower = Borrower(
            legal_name=payload.legal_name,
            industry_code=payload.industry_code.value,
            country_code=payload.country_code,
            base_currency=payload.base_currency,
            is_synthetic=payload.is_synthetic,
        )
        self.db.add(borrower)
        self.db.flush()
        record_audit_event(
            self.db,
            entity_type="borrower",
            entity_id=borrower.id,
            action="created",
            actor=actor,
            after_state={
                "legal_name": borrower.legal_name,
                "industry_code": borrower.industry_code,
                "country_code": borrower.country_code,
                "base_currency": borrower.base_currency,
                "is_synthetic": borrower.is_synthetic,
            },
        )
        self.db.commit()
        self.db.refresh(borrower)
        return borrower

    def get_by_id(self, borrower_id: uuid.UUID) -> Borrower | None:
        return self.db.get(Borrower, borrower_id)

    def list_paginated(
        self,
        *,
        limit: int,
        offset: int,
        industry_code: str | None = None,
    ) -> tuple[list[Borrower], int]:
        stmt = select(Borrower)
        count_stmt = select(func.count(Borrower.id))
        if industry_code:
            stmt = stmt.where(Borrower.industry_code == industry_code)
            count_stmt = count_stmt.where(Borrower.industry_code == industry_code)
        total = self.db.scalar(count_stmt) or 0
        items = list(
            self.db.scalars(
                stmt.order_by(Borrower.created_at.desc(), Borrower.legal_name.asc())
                .limit(limit)
                .offset(offset)
            )
        )
        return items, total
