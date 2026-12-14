"""Financial statement repository."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.errors import ConflictError
from app.db.models.financial_statement import FinancialLineItem, FinancialStatement
from app.repositories.audit_repo import record_audit_event
from app.schemas.financial_statement import FinancialStatementCreate


class StatementRepository:
    """Data access for financial statements and line items."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        borrower_id: uuid.UUID,
        payload: FinancialStatementCreate,
        actor: str = "system",
    ) -> FinancialStatement:
        statement = FinancialStatement(
            borrower_id=borrower_id,
            period_start=payload.period_start,
            period_end=payload.period_end,
            fiscal_year_label=payload.fiscal_year_label,
            statement_basis=payload.statement_basis.value,
            currency=payload.currency,
            unit_scale=payload.unit_scale.value,
            source_type=payload.source_type.value,
            source_reference=payload.source_reference,
            status=payload.status.value,
            revision=payload.revision,
        )
        for item in payload.line_items:
            statement.line_items.append(
                FinancialLineItem(
                    metric_code=item.metric_code.value,
                    reported_label=item.reported_label,
                    amount=item.amount,
                    is_missing=item.is_missing,
                    is_derived=item.is_derived,
                    derivation_formula=item.derivation_formula,
                    notes=item.notes,
                )
            )
        self.db.add(statement)
        try:
            self.db.flush()
            record_audit_event(
                self.db,
                entity_type="financial_statement",
                entity_id=statement.id,
                action="created",
                actor=actor,
                after_state={
                    "borrower_id": str(borrower_id),
                    "fiscal_year_label": statement.fiscal_year_label,
                    "statement_basis": statement.statement_basis,
                    "revision": statement.revision,
                    "line_item_count": len(statement.line_items),
                },
            )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                "A financial statement already exists for this borrower, "
                "period, basis, and revision.",
            ) from exc
        self.db.refresh(statement)
        return statement

    def get_by_id(self, statement_id: uuid.UUID) -> FinancialStatement | None:
        stmt = (
            select(FinancialStatement)
            .options(selectinload(FinancialStatement.line_items))
            .where(FinancialStatement.id == statement_id)
        )
        return self.db.scalar(stmt)

    def list_by_borrower(
        self,
        borrower_id: uuid.UUID,
        *,
        limit: int,
        offset: int,
    ) -> tuple[list[FinancialStatement], int]:
        count_stmt = select(func.count(FinancialStatement.id)).where(
            FinancialStatement.borrower_id == borrower_id
        )
        total = self.db.scalar(count_stmt) or 0
        stmt = (
            select(FinancialStatement)
            .where(FinancialStatement.borrower_id == borrower_id)
            .order_by(FinancialStatement.period_end.desc(), FinancialStatement.revision.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list(self.db.scalars(stmt))
        return items, total
