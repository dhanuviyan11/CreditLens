"""Credit assessment endpoints."""

import uuid

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.db.session import get_db
from app.repositories.assessment_repo import AssessmentRepository
from app.repositories.borrower_repo import BorrowerRepository
from app.schemas.assessment import (
    AssessmentCreate,
    AssessmentRead,
    AssessmentSummaryRead,
)
from app.schemas.common import PaginatedResponse

router = APIRouter(tags=["assessments"])
settings = get_settings()


@router.post(
    "/borrowers/{borrower_id}/assessments",
    response_model=AssessmentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_assessment(
    borrower_id: uuid.UUID,
    payload: AssessmentCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
) -> AssessmentRead:
    """Run and persist a reproducible credit assessment for a borrower statement."""
    repo = AssessmentRepository(db)
    assessment = repo.create_assessment(borrower_id, payload, idempotency_key=idempotency_key)
    return AssessmentRead.model_validate(assessment)


@router.get("/assessments/{assessment_id}", response_model=AssessmentRead)
def get_assessment(
    assessment_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> AssessmentRead:
    """Retrieve a persisted credit assessment with all metrics and reasons."""
    repo = AssessmentRepository(db)
    assessment = repo.get_by_id(assessment_id)
    if not assessment:
        raise NotFoundError("CreditAssessment", assessment_id)
    return AssessmentRead.model_validate(assessment)


@router.get(
    "/borrowers/{borrower_id}/assessments",
    response_model=PaginatedResponse[AssessmentSummaryRead],
)
def list_borrower_assessments(
    borrower_id: uuid.UUID,
    limit: int = Query(default=settings.default_page_size, ge=1, le=settings.max_page_size),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AssessmentSummaryRead]:
    """List assessments for a borrower."""
    if not BorrowerRepository(db).get_by_id(borrower_id):
        raise NotFoundError("Borrower", borrower_id)
    repo = AssessmentRepository(db)
    items, total = repo.list_by_borrower(borrower_id, limit=limit, offset=offset)
    return PaginatedResponse[AssessmentSummaryRead](
        items=[AssessmentSummaryRead.model_validate(a) for a in items],
        total=total,
        limit=limit,
        offset=offset,
    )
