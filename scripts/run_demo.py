"""End-to-end demonstration workflow using FastAPI TestClient."""

from fastapi.testclient import TestClient

from app.main import app


def run_end_to_end_demo(client: TestClient) -> dict:
    """Execute the documented end-to-end demo steps against the API."""
    borrowers = client.get("/api/v1/borrowers?limit=5&offset=0").json()
    first_borrower = borrowers["items"][0]
    borrower_id = first_borrower["id"]

    statements = client.get(f"/api/v1/borrowers/{borrower_id}/statements").json()
    latest_stmt_id = statements["items"][0]["id"]
    prior_stmt_id = statements["items"][1]["id"] if len(statements["items"]) > 1 else None

    assessment = client.post(
        f"/api/v1/borrowers/{borrower_id}/assessments",
        json={"statement_id": latest_stmt_id, "prior_statement_id": prior_stmt_id},
    ).json()

    stress = client.post(
        f"/api/v1/assessments/{assessment['id']}/stress-tests",
        json={
            "scenario_name": "demo_downside_20pct",
            "description": "Demo -20% revenue and +200bps interest rate shock",
            "revenue_shock_pct": "-20",
            "interest_rate_shock_bps": "200",
        },
    ).json()

    exposure = client.get("/api/v1/portfolio/exposure").json()
    expected_loss = client.get(
        "/api/v1/portfolio/expected-loss?illustrative_lgd=0.45&use_illustrative_band_pd=true"
    ).json()

    return {
        "borrower": first_borrower["legal_name"],
        "assessment_score": assessment["total_score"],
        "assessment_band": assessment["risk_band"],
        "stressed_score": stress["stressed_metrics"]["scorecard"]["total_score"],
        "portfolio_exposure": exposure["currencies"],
        "portfolio_expected_loss": expected_loss["currencies"],
    }


if __name__ == "__main__":
    with TestClient(app) as c:
        print(run_end_to_end_demo(c))
