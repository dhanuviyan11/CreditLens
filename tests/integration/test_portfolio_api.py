"""Integration tests for loan facilities and portfolio analytics APIs."""

from fastapi.testclient import TestClient


def test_facility_and_portfolio_endpoints(client: TestClient) -> None:
    b1 = client.post(
        "/api/v1/borrowers",
        json={
            "legal_name": "Alpha Infra",
            "industry_code": "INFRASTRUCTURE",
            "country_code": "IN",
            "base_currency": "INR",
            "is_synthetic": True,
        },
    ).json()["id"]

    f_resp = client.post(
        f"/api/v1/borrowers/{b1}/facilities",
        json={
            "facility_type": "term_loan",
            "committed_amount": "200.0000",
            "drawn_amount": "150.0000",
            "undrawn_commitment": "50.0000",
            "currency": "INR",
            "conversion_factor": "0.5000",
        },
    )
    assert f_resp.status_code == 201
    assert f_resp.json()["ead"] == "175.0000"

    exp = client.get("/api/v1/portfolio/exposure").json()
    assert exp["currencies"][0]["total_drawn"] == "150.0000"
    assert exp["currencies"][0]["total_ead"] == "175.0000"

    conc = client.get("/api/v1/portfolio/concentration?top_n=5").json()
    assert conc["by_industry"][0]["key"] == "INFRASTRUCTURE"
    assert conc["top_borrowers"][0]["drawn_share_pct"] == "100.00"

    # Without PD/LGD, facility is reported as missing risk data coverage
    el_missing = client.get("/api/v1/portfolio/expected-loss").json()
    assert el_missing["currencies"][0]["missing_risk_data_facilities"] == 1
    assert el_missing["currencies"][0]["total_expected_loss"] is None
