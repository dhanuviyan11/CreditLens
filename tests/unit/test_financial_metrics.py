"""Unit tests for pure Decimal financial computation engine."""

from datetime import date
from decimal import Decimal

from app.domain.entities import FinancialStatementInput
from app.domain.enums import CalculationStatus, StatementBasis, UnitScale
from app.domain.value_objects import LineItemInput
from app.services.financial_metrics import compute_all_metrics


def _make_stmt(
    values: dict[str, Decimal | None],
    *,
    statement_id: str = "s1",
    period_start: date = date(2024, 4, 1),
    period_end: date = date(2025, 3, 31),
    currency: str = "INR",
    unit_scale: UnitScale = UnitScale.CRORES,
) -> FinancialStatementInput:
    items = {
        k: LineItemInput(metric_code=k, amount=v, is_missing=(v is None)) for k, v in values.items()
    }
    return FinancialStatementInput(
        statement_id=statement_id,
        borrower_id="b1",
        period_start=period_start,
        period_end=period_end,
        fiscal_year_label="FY25",
        statement_basis=StatementBasis.STANDALONE,
        currency=currency,
        unit_scale=unit_scale,
        items=items,
    )


def test_all_13_metrics_normal_case() -> None:
    prior = _make_stmt(
        {
            "revenue": Decimal("800"),
            "ebitda": Decimal("160"),
        },
        statement_id="s0",
        period_start=date(2023, 4, 1),
        period_end=date(2024, 3, 31),
    )
    current = _make_stmt(
        {
            "revenue": Decimal("1000"),
            "ebitda": Decimal("220"),
            "ebit": Decimal("180"),
            "finance_cost": Decimal("30"),
            "profit_after_tax": Decimal("110"),
            "current_assets": Decimal("300"),
            "inventories": Decimal("60"),
            "cash_and_equivalents": Decimal("50"),
            "current_liabilities": Decimal("150"),
            "total_equity": Decimal("400"),
            "short_term_borrowings": Decimal("40"),
            "long_term_borrowings": Decimal("160"),
            "operating_cash_flow": Decimal("170"),
            "capital_expenditure": Decimal("50"),
            "principal_due": Decimal("40"),
            "interest_due": Decimal("28"),
        }
    )

    res = compute_all_metrics(current, prior)
    assert res["current_ratio"].value == Decimal("2.0000")
    assert res["quick_ratio"].value == Decimal("1.6000")
    assert res["debt_to_equity"].value == Decimal("0.5000")
    assert res["net_debt"].value == Decimal("150.0000")
    assert res["interest_coverage"].value == Decimal("6.0000")
    assert res["ebitda_margin"].value == Decimal("22.00")
    assert res["ebit_margin"].value == Decimal("18.00")
    assert res["net_profit_margin"].value == Decimal("11.00")
    assert res["revenue_growth"].value == Decimal("25.00")
    assert res["ebitda_growth"].value == Decimal("37.50")
    assert res["ocf_to_total_debt"].value == Decimal("0.8500")
    assert res["dscr"].value == Decimal("2.5000")
    assert res["free_cash_flow"].value == Decimal("120.0000")


def test_zero_denominators_return_not_calculable() -> None:
    stmt = _make_stmt(
        {
            "revenue": Decimal("0"),
            "ebitda": Decimal("0"),
            "ebit": Decimal("0"),
            "finance_cost": Decimal("0"),
            "profit_after_tax": Decimal("0"),
            "current_assets": Decimal("100"),
            "inventories": Decimal("20"),
            "current_liabilities": Decimal("0"),
            "total_equity": Decimal("0"),
            "short_term_borrowings": Decimal("0"),
            "long_term_borrowings": Decimal("0"),
            "operating_cash_flow": Decimal("10"),
            "principal_due": Decimal("0"),
            "interest_due": Decimal("0"),
        }
    )
    res = compute_all_metrics(stmt)
    for code in [
        "current_ratio",
        "quick_ratio",
        "debt_to_equity",
        "interest_coverage",
        "ebitda_margin",
        "ebit_margin",
        "net_profit_margin",
        "ocf_to_total_debt",
        "dscr",
    ]:
        assert res[code].status == CalculationStatus.NOT_CALCULABLE
        assert res[code].value is None


def test_missing_inputs_never_coerced_to_zero() -> None:
    stmt = _make_stmt({"revenue": Decimal("500"), "inventories": None})
    res = compute_all_metrics(stmt)
    assert res["current_ratio"].status == CalculationStatus.MISSING_INPUT
    assert "current_assets" in res["current_ratio"].missing_inputs
    assert "current_liabilities" in res["current_ratio"].missing_inputs
    assert res["quick_ratio"].status == CalculationStatus.MISSING_INPUT
    assert "inventories" in res["quick_ratio"].missing_inputs


def test_negative_equity_flagged_not_meaningful() -> None:
    stmt = _make_stmt(
        {
            "short_term_borrowings": Decimal("50"),
            "long_term_borrowings": Decimal("100"),
            "total_equity": Decimal("-25"),
        }
    )
    res = compute_all_metrics(stmt)
    assert res["debt_to_equity"].status == CalculationStatus.NOT_MEANINGFUL
    assert res["debt_to_equity"].value is None
    assert "Negative total_equity" in res["debt_to_equity"].warnings[0]


def test_negative_cash_flow_and_negative_capex_sign_convention() -> None:
    stmt = _make_stmt(
        {
            "operating_cash_flow": Decimal("-30"),
            "capital_expenditure": Decimal("-20"),
            "short_term_borrowings": Decimal("50"),
            "long_term_borrowings": Decimal("50"),
        }
    )
    res = compute_all_metrics(stmt)
    assert res["ocf_to_total_debt"].value == Decimal("-0.3000")
    assert "Operating cash flow is negative." in res["ocf_to_total_debt"].warnings
    assert res["free_cash_flow"].value == Decimal("-50.0000")
    assert any("normalised" in w for w in res["free_cash_flow"].warnings)


def test_derived_ebitda_and_dscr_proxy_labelled() -> None:
    stmt = _make_stmt(
        {
            "revenue": Decimal("200"),
            "ebit": Decimal("30"),
            "depreciation_amortisation": Decimal("10"),
            "principal_due": Decimal("15"),
            "interest_due": Decimal("5"),
        }
    )
    res = compute_all_metrics(stmt)
    assert res["ebitda_margin"].value == Decimal("20.00")
    assert any("EBITDA derived" in w for w in res["ebitda_margin"].warnings)
    assert res["dscr"].value == Decimal("2.0000")
    assert "proxy" in res["dscr"].formula_description
    assert any("EBITDA proxy" in w for w in res["dscr"].warnings)


def test_currency_and_period_length_mismatches_block_growth() -> None:
    curr = _make_stmt({"revenue": Decimal("100")}, currency="USD")
    prior_fx = _make_stmt(
        {"revenue": Decimal("80")},
        currency="INR",
        period_start=date(2023, 4, 1),
        period_end=date(2024, 3, 31),
    )
    res_fx = compute_all_metrics(curr, prior_fx)
    assert res_fx["revenue_growth"].status == CalculationStatus.NOT_MEANINGFUL
    assert any("Currency mismatch" in w for w in res_fx["revenue_growth"].warnings)

    prior_qtr = _make_stmt(
        {"revenue": Decimal("25")},
        currency="USD",
        period_start=date(2024, 1, 1),
        period_end=date(2024, 3, 31),
    )
    res_qtr = compute_all_metrics(curr, prior_qtr)
    assert res_qtr["revenue_growth"].status == CalculationStatus.NOT_MEANINGFUL
    assert any("Period length mismatch" in w for w in res_qtr["revenue_growth"].warnings)


def test_large_decimal_values_retain_precision() -> None:
    stmt = _make_stmt(
        {
            "short_term_borrowings": Decimal("1000000000000.1234"),
            "long_term_borrowings": Decimal("2000000000000.5678"),
            "cash_and_equivalents": Decimal("0.6912"),
        }
    )
    res = compute_all_metrics(stmt)
    assert res["net_debt"].value == Decimal("3000000000000.0000")
