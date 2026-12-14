"""Repository for scorecard versions and credit assessments."""

import hashlib
import json
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import ConflictError, NotFoundError, ValidationAppError
from app.db.models.assessment import (
    AssessmentMetric,
    AssessmentReason,
    CreditAssessment,
    ScorecardVersion,
)
from app.repositories.audit_repo import record_audit_event
from app.repositories.borrower_repo import BorrowerRepository
from app.repositories.statement_repo import StatementRepository
from app.schemas.assessment import AssessmentCreate
from app.services.financial_metrics import compute_all_metrics, statement_from_orm
from app.services.scorecard import DEFAULT_SCORECARD_CONFIG, evaluate_scorecard


def _compute_request_hash(borrower_id: uuid.UUID, payload: AssessmentCreate) -> str:
    raw = json.dumps(
        {
            "borrower_id": str(borrower_id),
            "statement_id": str(payload.statement_id),
            "prior_statement_id": str(payload.prior_statement_id)
            if payload.prior_statement_id
            else None,
            "scorecard_version_name": payload.scorecard_version_name,
        },
        sort_keys=True,
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class AssessmentRepository:
    """Data access and orchestration for reproducible credit assessments."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_or_create_default_scorecard_version(self) -> ScorecardVersion:
        stmt = select(ScorecardVersion).where(
            ScorecardVersion.version_name == DEFAULT_SCORECARD_CONFIG.version_name
        )
        version = self.db.scalar(stmt)
        if version is None:
            version = ScorecardVersion(
                version_name=DEFAULT_SCORECARD_CONFIG.version_name,
                configuration=DEFAULT_SCORECARD_CONFIG.to_dict(),
                is_active=True,
            )
            self.db.add(version)
            self.db.flush()
        return version

    def get_scorecard_version_by_name(self, name: str | None) -> ScorecardVersion:
        if not name or name == DEFAULT_SCORECARD_CONFIG.version_name:
            return self.get_or_create_default_scorecard_version()
        stmt = select(ScorecardVersion).where(ScorecardVersion.version_name == name)
        version = self.db.scalar(stmt)
        if version is None:
            raise NotFoundError("ScorecardVersion", name)
        return version

    def create_assessment(
        self,
        borrower_id: uuid.UUID,
        payload: AssessmentCreate,
        *,
        idempotency_key: str | None = None,
        actor: str = "system",
    ) -> CreditAssessment:
        req_hash = _compute_request_hash(borrower_id, payload)
        if idempotency_key:
            existing = self.db.scalar(
                select(CreditAssessment)
                .options(
                    selectinload(CreditAssessment.metrics),
                    selectinload(CreditAssessment.reasons),
                )
                .where(CreditAssessment.idempotency_key == idempotency_key)
            )
            if existing is not None:
                if existing.request_hash != req_hash:
                    raise ConflictError(
                        "Idempotency-Key already used with a different request payload."
                    )
                return existing

        borrower = BorrowerRepository(self.db).get_by_id(borrower_id)
        if borrower is None:
            raise NotFoundError("Borrower", borrower_id)

        stmt_repo = StatementRepository(self.db)
        current_stmt = stmt_repo.get_by_id(payload.statement_id)
        if current_stmt is None:
            raise NotFoundError("FinancialStatement", payload.statement_id)
        if current_stmt.borrower_id != borrower_id:
            raise ValidationAppError("Statement does not belong to the specified borrower.")

        prior_stmt = None
        if payload.prior_statement_id is not None:
            prior_stmt = stmt_repo.get_by_id(payload.prior_statement_id)
            if prior_stmt is None:
                raise NotFoundError("FinancialStatement", payload.prior_statement_id)
            if prior_stmt.borrower_id != borrower_id:
                raise ValidationAppError(
                    "Prior statement does not belong to the specified borrower."
                )

        sc_version = self.get_scorecard_version_by_name(payload.scorecard_version_name)

        current_domain = statement_from_orm(current_stmt)
        prior_domain = statement_from_orm(prior_stmt) if prior_stmt else None
        metrics = compute_all_metrics(current_domain, prior_domain)
        sc_output = evaluate_scorecard(
            metrics, DEFAULT_SCORECARD_CONFIG, industry_code=borrower.industry_code
        )

        assessment = CreditAssessment(
            borrower_id=borrower_id,
            statement_id=current_stmt.id,
            prior_statement_id=prior_stmt.id if prior_stmt else None,
            scorecard_version_id=sc_version.id,
            status=sc_output.status.value,
            total_score=sc_output.total_score,
            risk_band=sc_output.risk_band.value,
            component_scores={
                k: str(v) if v is not None else None for k, v in sc_output.component_scores.items()
            },
            assumptions=sc_output.assumptions,
            warnings=sc_output.warnings,
            idempotency_key=idempotency_key,
            request_hash=req_hash,
        )

        for m in metrics.values():
            assessment.metrics.append(
                AssessmentMetric(
                    metric_code=m.metric_code,
                    metric_value=m.value,
                    unit=m.unit,
                    calculation_status=m.status.value,
                    formula_description=m.formula_description,
                    warnings=m.warnings,
                )
            )
        for r in sc_output.reasons:
            assessment.reasons.append(
                AssessmentReason(
                    category=r.category,
                    reason_code=r.reason_code,
                    description=r.description,
                    impact=r.impact.value,
                    contribution=r.contribution,
                )
            )

        self.db.add(assessment)
        self.db.flush()
        record_audit_event(
            self.db,
            entity_type="credit_assessment",
            entity_id=assessment.id,
            action="created",
            actor=actor,
            after_state={
                "borrower_id": str(borrower_id),
                "statement_id": str(current_stmt.id),
                "scorecard_version": sc_version.version_name,
                "status": assessment.status,
                "total_score": str(assessment.total_score)
                if assessment.total_score is not None
                else None,
                "risk_band": assessment.risk_band,
            },
        )
        self.db.commit()
        self.db.refresh(assessment)
        return self.get_by_id(assessment.id)  # type: ignore[return-value]

    def get_by_id(self, assessment_id: uuid.UUID) -> CreditAssessment | None:
        stmt = (
            select(CreditAssessment)
            .options(
                selectinload(CreditAssessment.metrics),
                selectinload(CreditAssessment.reasons),
            )
            .where(CreditAssessment.id == assessment_id)
        )
        return self.db.scalar(stmt)

    def list_by_borrower(
        self, borrower_id: uuid.UUID, *, limit: int, offset: int
    ) -> tuple[list[CreditAssessment], int]:
        count_stmt = select(func.count(CreditAssessment.id)).where(
            CreditAssessment.borrower_id == borrower_id
        )
        total = self.db.scalar(count_stmt) or 0
        stmt = (
            select(CreditAssessment)
            .where(CreditAssessment.borrower_id == borrower_id)
            .order_by(CreditAssessment.assessment_date.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list(self.db.scalars(stmt))
        return items, total
