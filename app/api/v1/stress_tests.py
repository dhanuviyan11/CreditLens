"""Stress testing endpoints."""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.session import get_db
from app.repositories.stress_test_repo import StressTestRepository
from app.schemas.stress_test import StressTestRequest, StressTestResultRead

router = APIRouter(tags=["stress-tests"])


@router.post(
    "/assessments/{assessment_id}/stress-tests",
    response_model=StressTestResultRead,
    status_code=status.HTTP_201_CREATED,
)
def run_stress_test_endpoint(
    assessment_id: uuid.UUID,
    payload: StressTestRequest,
    db: Session = Depends(get_db),
) -> StressTestResultRead:
    """Run a configurable stress scenario against an assessment without mutating source data."""
    result = StressTestRepository(db).run_and_persist(assessment_id, payload)
    return StressTestResultRead.model_validate(result)


@router.get("/stress-tests/{result_id}", response_model=StressTestResultRead)
def get_stress_test_result(
    result_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> StressTestResultRead:
    """Retrieve a persisted stress test result."""
    result = StressTestRepository(db).get_by_id(result_id)
    if not result:
        raise NotFoundError("StressTestResult", result_id)
    return StressTestResultRead.model_validate(result)
