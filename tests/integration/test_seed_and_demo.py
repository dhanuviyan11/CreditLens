"""Integration tests for deterministic demo seeding and end-to-end demo workflow."""

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.borrower import Borrower
from scripts.run_demo import run_end_to_end_demo
from scripts.seed_demo import seed_demo_data


def test_seed_demo_data_is_deterministic_and_rerunnable(db_session: Session) -> None:
    first = seed_demo_data(db_session)
    assert first["borrowers_created"] == 30
    assert first["facilities_created"] == 30
    assert first["statements_created"] > 100

    # Rerun must be a safe no-op without duplicating records
    second = seed_demo_data(db_session)
    assert second == {
        "borrowers_created": 0,
        "statements_created": 0,
        "facilities_created": 0,
    }
    total_borrowers = db_session.scalar(select(func.count(Borrower.id)))
    assert total_borrowers == 30


def test_end_to_end_demo_workflow(client: TestClient, db_session: Session) -> None:
    seed_demo_data(db_session)
    summary = run_end_to_end_demo(client)
    assert summary["assessment_score"] is not None
    assert summary["stressed_score"] is not None
    assert len(summary["portfolio_exposure"]) == 1
    assert len(summary["portfolio_expected_loss"]) == 1
