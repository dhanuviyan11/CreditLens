"""Unit tests for the rule-based credit scorecard."""

from datetime import date
from decimal import Decimal

import pytest

from app.domain.entities import FinancialStatementInput
from app.domain.enums import AssessmentStatus, RiskBand, StatementBasis, UnitScale
from app.domain.value_objects import LineItemInput
from app.services.financial_metrics import compute_all_metrics
from app.services.scorecard import (
    DEFAULT_SCORECARD_CONFIG,
    ScorecardConfig,
    evaluate_scorecard,
)


def _stmt(values: dict[str, Decimal | None]) -> FinancialStatementInput:
    return FinancialStatementInput(
        statement_id="s1",
        borrower_id="b1",
        period_start=date(2024, 4, 1),
        period_end=date(2025, 3, 31),
        fiscal_year_label="FY25",
        statement_basis=StatementBasis.STANDALONE,
        currency="INR",
        unit_scale=UnitScale.CRORES,
        items={
            k: LineItemInput(metric_code=k, amount=v, is_missing=(v is None))
            for k, v in values.items()
        },
    )


def test_scorecard_weights_must_sum_to_100() -> None:
    with pytest.raises(ValueError, match="sum to 100"):
        ScorecardConfig(
            version_name="bad",
            weights={
                "liquidity": Decimal("20"),
                "leverage": Decimal("25"),
                "profitability": Decimal("20"),
                "debt_servicing": Decimal("25"),
                "cash_flow_quality": Decimal("20"),
            },
        )


def test_healthy_borrower_scores_low_risk_and_deterministic() -> None:
    stmt = _stmt(
        {
            "revenue": Decimal("1000"),
            "ebitda": Decimal("280"),
            "ebit": Decimal("230"),
            "finance_cost": Decimal("25"),
            "profit_after_tax": Decimal("160"),
            "current_assets": Decimal("400"),
            "inventories": Decimal("50"),
            "cash_and_equivalents": Decimal("100"),
            "current_liabilities": Decimal("150"),
            "total_equity": Decimal("600"),
            "short_term_borrowings": Decimal("40"),
            "long_term_borrowings": Decimal("160"),
            "operating_cash_flow": Decimal("200"),
            "capital_expenditure": Decimal("40"),
            "principal_due": Decimal("40"),
            "interest_due": Decimal("20"),
        }
    )
    metrics = compute_all_metrics(stmt)
    out1 = evaluate_scorecard(metrics, DEFAULT_SCORECARD_CONFIG)
    out2 = evaluate_scorecard(metrics, DEFAULT_SCORECARD_CONFIG)
    assert out1 == out2
    assert out1.status == AssessmentStatus.COMPLETE
    assert out1.total_score is not None
    assert out1.total_score >= Decimal("80")
    assert out1.risk_band == RiskBand.LOW
    assert len(out1.reasons) >= 5


def test_missing_critical_inputs_produce_incomplete_assessment() -> None:
    stmt = _stmt({"revenue": Decimal("500")})
    metrics = compute_all_metrics(stmt)
    out = evaluate_scorecard(metrics, DEFAULT_SCORECARD_CONFIG)
    assert out.status == AssessmentStatus.INCOMPLETE
    assert out.risk_band == RiskBand.INCOMPLETE
    assert out.total_score is None
    assert any("incomplete" in w.lower() for w in out.warnings)


def test_negative_equity_scores_zero_leverage_component() -> None:
    stmt = _stmt(
        {
            "revenue": Decimal("500"),
            "ebitda": Decimal("50"),
            "ebit": Decimal("30"),
            "finance_cost": Decimal("20"),
            "profit_after_tax": Decimal("-10"),
            "current_assets": Decimal("120"),
            "inventories": Decimal("30"),
            "current_liabilities": Decimal("100"),
            "total_equity": Decimal("-50"),
            "short_term_borrowings": Decimal("80"),
            "long_term_borrowings": Decimal("120"),
            "operating_cash_flow": Decimal("15"),
            "capital_expenditure": Decimal("10"),
            "principal_due": Decimal("30"),
            "interest_due": Decimal("15"),
        }
    )
    metrics = compute_all_metrics(stmt)
    out = evaluate_scorecard(metrics, DEFAULT_SCORECARD_CONFIG)
    assert out.component_scores["leverage"] == Decimal("0.00")
    assert any(r.reason_code == "LEV_NEGATIVE_EQUITY" for r in out.reasons)
