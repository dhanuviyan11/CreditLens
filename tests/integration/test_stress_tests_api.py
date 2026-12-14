"""Integration tests for stress test API and baseline immutability."""

from fastapi.testclient import TestClient

from tests.integration.test_assessments import _create_borrower_and_statement


def test_run_and_retrieve_stress_test_without_mutating_statement(client: TestClient) -> None:
    borrower_id, stmt_id = _create_borrower_and_statement(client)
    a_resp = client.post(
        f"/api/v1/borrowers/{borrower_id}/assessments",
        json={"statement_id": stmt_id},
    )
    assert a_resp.status_code == 201
    assessment_id = a_resp.json()["id"]

    st_resp = client.post(
        f"/api/v1/assessments/{assessment_id}/stress-tests",
        json={
            "scenario_name": "rate_and_margin_shock",
            "description": "-15% revenue, +250bps interest",
            "revenue_shock_pct": "-15",
            "operating_cost_shock_pct": "5",
            "interest_rate_shock_bps": "250",
            "receivables_delay_days": 15,
        },
    )
    assert st_resp.status_code == 201
    st_data = st_resp.json()
    assert float(st_data["stressed_metrics"]["scorecard"]["total_score"]) < float(
        st_data["baseline_metrics"]["scorecard"]["total_score"]
    )

    get_resp = client.get(f"/api/v1/stress-tests/{st_data['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == st_data["id"]

    # Verify source statement revenue was NOT mutated
    stmt_after = client.get(f"/api/v1/statements/{stmt_id}").json()
    rev_item = next(i for i in stmt_after["line_items"] if i["metric_code"] == "revenue")
    assert rev_item["amount"] == "1000.0000"
