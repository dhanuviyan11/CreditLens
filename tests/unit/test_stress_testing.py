"""Unit tests for non-mutating stress testing engine."""

from datetime import date
from decimal import Decimal

import pytest

from app.domain.entities import FinancialStatementInput
from app.domain.enums import StatementBasis, UnitScale
from app.domain.value_objects import LineItemInput
from app.services.stress_testing import StressScenarioConfig, run_stress_test


def _baseline_stmt() -> FinancialStatementInput:
    vals = {
        "revenue": Decimal("1000"),
        "ebitda": Decimal("250"),
        "ebit": Decimal("200"),
        "finance_cost": Decimal("25"),
        "profit_after_tax": Decimal("130"),
        "current_assets": Decimal("300"),
        "inventories": Decimal("50"),
        "cash_and_equivalents": Decimal("80"),
        "current_liabilities": Decimal("150"),
        "total_equity": Decimal("400"),
        "short_term_borrowings": Decimal("50"),
        "long_term_borrowings": Decimal("150"),
        "operating_cash_flow": Decimal("180"),
        "capital_expenditure": Decimal("40"),
        "principal_due": Decimal("30"),
        "interest_due": Decimal("20"),
    }
    return FinancialStatementInput(
        statement_id="s1",
        borrower_id="b1",
        period_start=date(2024, 4, 1),
        period_end=date(2025, 3, 31),
        fiscal_year_label="FY25",
        statement_basis=StatementBasis.STANDALONE,
        currency="INR",
        unit_scale=UnitScale.CRORES,
        items={k: LineItemInput(metric_code=k, amount=v) for k, v in vals.items()},
    )


def test_scenario_boundary_validation() -> None:
    with pytest.raises(ValueError, match="revenue_shock_pct"):
        StressScenarioConfig(
            name="invalid", description="too severe", revenue_shock_pct=Decimal("-95")
        )
    with pytest.raises(ValueError, match="interest_rate_shock_bps"):
        StressScenarioConfig(
            name="invalid2", description="too high", interest_rate_shock_bps=Decimal("2500")
        )


def test_stress_test_does_not_mutate_baseline_and_recomputes_metrics() -> None:
    baseline = _baseline_stmt()
    orig_rev = baseline.get_value("revenue")
    orig_ebitda = baseline.get_value("ebitda")

    scenario = StressScenarioConfig(
        name="severe_downturn",
        description="-20% revenue, +300bps rates, 30d receivables delay",
        revenue_shock_pct=Decimal("-20"),
        operating_cost_shock_pct=Decimal("0"),
        interest_rate_shock_bps=Decimal("300"),
        receivables_delay_days=30,
    )
    comp = run_stress_test(baseline, scenario)

    # Baseline input remains completely unchanged
    assert baseline.get_value("revenue") == orig_rev
    assert baseline.get_value("ebitda") == orig_ebitda

    assert comp.stressed_score is not None
    assert comp.baseline_score is not None
    assert comp.stressed_score < comp.baseline_score
    assert Decimal(comp.stressed_metrics["metrics"]["interest_coverage"]["value"]) < Decimal(
        comp.baseline_metrics["metrics"]["interest_coverage"]["value"]
    )
