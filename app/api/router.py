"""Top-level API v1 router."""

from fastapi import APIRouter

from app.api.v1 import (
    assessments,
    borrowers,
    facilities,
    financial_statements,
    portfolio,
    stress_tests,
)

api_router = APIRouter()
api_router.include_router(borrowers.router)
api_router.include_router(financial_statements.router)
api_router.include_router(assessments.router)
api_router.include_router(facilities.router)
api_router.include_router(portfolio.router)
api_router.include_router(stress_tests.router)
