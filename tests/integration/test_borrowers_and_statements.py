"""Integration tests for borrower and financial statement persistence and APIs."""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.audit_event import AuditEvent


def _sample_borrower_payload(**overrides) -> dict:
    base = {
        "legal_name": "Apex Synthetic Manufacturing Ltd",
        "industry_code": "MANUFACTURING",
        "country_code": "IN",
        "base_currency": "INR",
        "is_synthetic": True,
    }
    base.update(overrides)
    return base


def _sample_statement_payload(**overrides) -> dict:
    base = {
        "period_start": "2024-04-01",
        "period_end": "2025-03-31",
        "fiscal_year_label": "FY2025",
        "statement_basis": "standalone",
        "currency": "INR",
        "unit_scale": "crores",
        "source_type": "synthetic",
        "source_reference": "SYNTH-FY25",
        "status": "final",
        "revision": 1,
        "line_items": [
            {
                "metric_code": "revenue",
                "reported_label": "Revenue from Operations",
                "amount": "500.0000",
                "is_missing": False,
            },
            {
                "metric_code": "ebitda",
                "reported_label": "Derived EBITDA",
                "amount": "75.0000",
                "is_missing": False,
                "is_derived": True,
                "derivation_formula": "ebit + depreciation_amortisation",
            },
            {
                "metric_code": "other_income",
                "reported_label": "Other Income",
                "amount": None,
                "is_missing": True,
                "notes": "Not disclosed separately",
            },
        ],
    }
    base.update(overrides)
    return base


def test_create_and_get_borrower(client: TestClient, db_session: Session) -> None:
    resp = client.post("/api/v1/borrowers", json=_sample_borrower_payload())
    assert resp.status_code == 201
    data = resp.json()
    assert data["legal_name"] == "Apex Synthetic Manufacturing Ltd"
    assert data["industry_code"] == "MANUFACTURING"
    assert data["country_code"] == "IN"
    assert data["base_currency"] == "INR"

    borrower_id = data["id"]
    get_resp = client.get(f"/api/v1/borrowers/{borrower_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == borrower_id

    events = list(db_session.scalars(select(AuditEvent)))
    assert len(events) == 1
    assert events[0].entity_type == "borrower"
    assert events[0].action == "created"


def test_list_borrowers_pagination_and_filter(client: TestClient) -> None:
    client.post("/api/v1/borrowers", json=_sample_borrower_payload(legal_name="B1"))
    client.post(
        "/api/v1/borrowers",
        json=_sample_borrower_payload(legal_name="B2", industry_code="IT_SERVICES"),
    )
    client.post("/api/v1/borrowers", json=_sample_borrower_payload(legal_name="B3"))

    page1 = client.get("/api/v1/borrowers?limit=2&offset=0")
    assert page1.status_code == 200
    assert page1.json()["total"] == 3
    assert len(page1.json()["items"]) == 2

    filtered = client.get("/api/v1/borrowers?industry_code=IT_SERVICES")
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["legal_name"] == "B2"


def test_reject_invalid_borrower_payload(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/borrowers",
        json=_sample_borrower_payload(country_code="IND", base_currency="12"),
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "request_validation_error"


def test_get_unknown_borrower_returns_404(client: TestClient) -> None:
    resp = client.get(f"/api/v1/borrowers/{uuid.uuid4()}")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"


def test_create_and_retrieve_financial_statement(client: TestClient) -> None:
    b_resp = client.post("/api/v1/borrowers", json=_sample_borrower_payload())
    borrower_id = b_resp.json()["id"]

    s_resp = client.post(
        f"/api/v1/borrowers/{borrower_id}/statements",
        json=_sample_statement_payload(),
    )
    assert s_resp.status_code == 201
    s_data = s_resp.json()
    assert len(s_data["line_items"]) == 3

    list_resp = client.get(f"/api/v1/borrowers/{borrower_id}/statements")
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1

    get_resp = client.get(f"/api/v1/statements/{s_data['id']}")
    assert get_resp.status_code == 200
    items_by_code = {i["metric_code"]: i for i in get_resp.json()["line_items"]}
    assert items_by_code["other_income"]["is_missing"] is True
    assert items_by_code["other_income"]["amount"] is None
    assert items_by_code["ebitda"]["is_derived"] is True


def test_reject_duplicate_statement(client: TestClient) -> None:
    b_resp = client.post("/api/v1/borrowers", json=_sample_borrower_payload())
    borrower_id = b_resp.json()["id"]

    first = client.post(
        f"/api/v1/borrowers/{borrower_id}/statements",
        json=_sample_statement_payload(),
    )
    assert first.status_code == 201

    dup = client.post(
        f"/api/v1/borrowers/{borrower_id}/statements",
        json=_sample_statement_payload(),
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "conflict"


def test_reject_invalid_line_items(client: TestClient) -> None:
    b_resp = client.post("/api/v1/borrowers", json=_sample_borrower_payload())
    borrower_id = b_resp.json()["id"]

    # Non-missing item with null amount
    bad1 = _sample_statement_payload(
        line_items=[
            {
                "metric_code": "revenue",
                "reported_label": "Revenue",
                "amount": None,
                "is_missing": False,
            }
        ]
    )
    assert client.post(f"/api/v1/borrowers/{borrower_id}/statements", json=bad1).status_code == 422

    # Missing item with non-null amount
    bad2 = _sample_statement_payload(
        line_items=[
            {
                "metric_code": "revenue",
                "reported_label": "Revenue",
                "amount": "0.0000",
                "is_missing": True,
            }
        ]
    )
    assert client.post(f"/api/v1/borrowers/{borrower_id}/statements", json=bad2).status_code == 422

    # Duplicate metric code in same statement
    bad3 = _sample_statement_payload(
        line_items=[
            {
                "metric_code": "revenue",
                "reported_label": "Rev 1",
                "amount": "10.0000",
                "is_missing": False,
            },
            {
                "metric_code": "revenue",
                "reported_label": "Rev 2",
                "amount": "20.0000",
                "is_missing": False,
            },
        ]
    )
    assert client.post(f"/api/v1/borrowers/{borrower_id}/statements", json=bad3).status_code == 422
