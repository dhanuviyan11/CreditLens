"""Tests for health and readiness endpoints."""

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.db.session import get_db
from app.main import create_app


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "CreditLens"


def test_dashboard_root_and_static_assets_served(client: TestClient) -> None:
    root = client.get("/")
    assert root.status_code == 200
    assert "CreditLens" in root.text
    assert client.get("/static/styles.css").status_code == 200
    assert client.get("/static/app.js").status_code == 200


def test_ready_returns_200_when_db_ok(monkeypatch) -> None:
    app = create_app()

    def override_get_db():
        yield object()

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr("app.main.check_database_connectivity", lambda _db: True)

    with TestClient(app) as test_client:
        response = test_client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected"}


def test_ready_returns_503_when_db_unavailable(monkeypatch) -> None:
    app = create_app()

    def override_get_db():
        yield object()

    def fail_db(_db):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr("app.main.check_database_connectivity", fail_db)

    with TestClient(app) as test_client:
        response = test_client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "database": "unavailable"}
