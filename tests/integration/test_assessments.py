"""Integration tests for credit assessments API and reproducibility."""

from fastapi.testclient import TestClient


def _create_borrower_and_statement(client: TestClient) -> tuple[str, str]:
    b_resp = client.post(
        "/api/v1/borrowers",
        json={
            "legal_name": "Meridian Synthetic Tech Ltd",
            "industry_code": "IT_SERVICES",
            "country_code": "IN",
            "base_currency": "INR",
            "is_synthetic": True,
        },
    )
    assert b_resp.status_code == 201
    borrower_id = b_resp.json()["id"]

    items = [
        ("revenue", "1000"),
        ("ebitda", "250"),
        ("ebit", "210"),
        ("finance_cost", "25"),
        ("profit_after_tax", "140"),
        ("current_assets", "350"),
        ("inventories", "20"),
        ("cash_and_equivalents", "120"),
        ("current_liabilities", "140"),
        ("total_equity", "500"),
        ("short_term_borrowings", "30"),
        ("long_term_borrowings", "120"),
        ("operating_cash_flow", "180"),
        ("capital_expenditure", "40"),
        ("principal_due", "35"),
        ("interest_due", "20"),
    ]
    s_resp = client.post(
        f"/api/v1/borrowers/{borrower_id}/statements",
        json={
            "period_start": "2024-04-01",
            "period_end": "2025-03-31",
            "fiscal_year_label": "FY2025",
            "statement_basis": "standalone",
            "currency": "INR",
            "unit_scale": "crores",
            "source_type": "synthetic",
            "line_items": [
                {"metric_code": k, "reported_label": k, "amount": v, "is_missing": False}
                for k, v in items
            ],
        },
    )
    assert s_resp.status_code == 201
    return borrower_id, s_resp.json()["id"]


def test_create_retrieve_and_list_assessments(client: TestClient) -> None:
    borrower_id, stmt_id = _create_borrower_and_statement(client)

    a_resp = client.post(
        f"/api/v1/borrowers/{borrower_id}/assessments",
        json={"statement_id": stmt_id},
        headers={"Idempotency-Key": "idem-001"},
    )
    assert a_resp.status_code == 201
    data = a_resp.json()
    assert data["status"] == "complete"
    assert float(data["total_score"]) >= 80.0
    assert data["risk_band"] == "LOW"
    assert len(data["metrics"]) == 13
    assert len(data["reasons"]) >= 5

    # Idempotent replay returns same assessment ID
    replay = client.post(
        f"/api/v1/borrowers/{borrower_id}/assessments",
        json={"statement_id": stmt_id},
        headers={"Idempotency-Key": "idem-001"},
    )
    assert replay.status_code == 201
    assert replay.json()["id"] == data["id"]

    # Retrieve by ID
    get_resp = client.get(f"/api/v1/assessments/{data['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == data["id"]

    # List by borrower
    list_resp = client.get(f"/api/v1/borrowers/{borrower_id}/assessments")
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1
