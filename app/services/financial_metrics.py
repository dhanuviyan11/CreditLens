"""Pure Decimal-based financial computation engine.

All functions in this module are pure and independent of FastAPI and SQLAlchemy.
Missing inputs are never silently coerced to zero.
"""

from decimal import ROUND_HALF_UP, Decimal

from app.domain.entities import FinancialStatementInput
from app.domain.enums import CalculationStatus, MetricCode
from app.domain.value_objects import LineItemInput, MetricResult

RATIO_QUANT = Decimal("0.0001")
PCT_QUANT = Decimal("0.01")
HUNDRED = Decimal("100")


def _q_ratio(val: Decimal) -> Decimal:
    return val.quantize(RATIO_QUANT, rounding=ROUND_HALF_UP)


def _q_pct(val: Decimal) -> Decimal:
    return val.quantize(PCT_QUANT, rounding=ROUND_HALF_UP)


def _missing_result(
    code: str,
    unit: str,
    formula: str,
    missing: list[str],
    warnings: list[str] | None = None,
) -> MetricResult:
    return MetricResult(
        metric_code=code,
        value=None,
        unit=unit,
        status=CalculationStatus.MISSING_INPUT,
        formula_description=formula,
        missing_inputs=missing,
        warnings=warnings or [],
    )


def _resolve_ebitda(
    stmt: FinancialStatementInput,
) -> tuple[Decimal | None, str, list[str], list[str]]:
    """Resolve EBITDA from reported value or derive as EBIT + D&A."""
    item = stmt.items.get(MetricCode.EBITDA.value)
    if item is not None and not item.is_missing and item.amount is not None:
        prov = "derived" if item.is_derived else "reported"
        warnings = (
            [f"EBITDA marked derived in source statement ({item.derivation_formula})."]
            if item.is_derived
            else []
        )
        return item.amount, prov, [], warnings

    ebit = stmt.get_value(MetricCode.EBIT.value)
    da = stmt.get_value(MetricCode.DEPRECIATION_AMORTISATION.value)
    if ebit is not None and da is not None:
        return (
            ebit + da,
            "derived_ebit_plus_da",
            [],
            ["EBITDA derived as EBIT + depreciation_amortisation."],
        )

    missing: list[str] = []
    if item is None or item.is_missing:
        missing.append(MetricCode.EBITDA.value)
    if ebit is None:
        missing.append(MetricCode.EBIT.value)
    if da is None:
        missing.append(MetricCode.DEPRECIATION_AMORTISATION.value)
    return None, "missing", missing, []


def _resolve_total_debt(
    stmt: FinancialStatementInput,
) -> tuple[Decimal | None, list[str]]:
    """Resolve interest-bearing debt as short_term_borrowings + long_term_borrowings."""
    st = stmt.get_value(MetricCode.SHORT_TERM_BORROWINGS.value)
    lt = stmt.get_value(MetricCode.LONG_TERM_BORROWINGS.value)
    missing: list[str] = []
    if st is None:
        missing.append(MetricCode.SHORT_TERM_BORROWINGS.value)
    if lt is None:
        missing.append(MetricCode.LONG_TERM_BORROWINGS.value)
    if missing:
        return None, missing
    assert st is not None and lt is not None
    return st + lt, []


def _periods_comparable(
    current: FinancialStatementInput, prior: FinancialStatementInput
) -> tuple[bool, list[str]]:
    """Validate currency, basis, and period length compatibility for growth metrics."""
    warnings: list[str] = []
    if current.currency != prior.currency:
        warnings.append(
            f"Currency mismatch between current ({current.currency}) "
            f"and prior ({prior.currency}) statements without FX conversion."
        )
        return False, warnings
    if current.unit_scale != prior.unit_scale:
        warnings.append(
            f"Unit scale mismatch between current ({current.unit_scale}) "
            f"and prior ({prior.unit_scale}) statements."
        )
        return False, warnings
    if current.period_end <= prior.period_end:
        warnings.append("Prior statement period_end is not earlier than current period_end.")
        return False, warnings
    diff_days = abs(current.period_days - prior.period_days)
    if diff_days > 35:
        warnings.append(
            f"Period length mismatch: current ({current.period_days}d) vs "
            f"prior ({prior.period_days}d); annual and interim periods are not comparable."
        )
        return False, warnings
    return True, warnings


def compute_all_metrics(
    current: FinancialStatementInput,
    prior: FinancialStatementInput | None = None,
) -> dict[str, MetricResult]:
    """Compute all 13 standard financial metrics with provenance and edge-case handling."""
    results: dict[str, MetricResult] = {}
    unit_ccy = f"{current.currency} ({current.unit_scale.value})"

    ca = current.get_value(MetricCode.CURRENT_ASSETS.value)
    inv = current.get_value(MetricCode.INVENTORIES.value)
    cl = current.get_value(MetricCode.CURRENT_LIABILITIES.value)
    cash = current.get_value(MetricCode.CASH_AND_EQUIVALENTS.value)
    equity = current.get_value(MetricCode.TOTAL_EQUITY.value)
    rev = current.get_value(MetricCode.REVENUE.value)
    ebit = current.get_value(MetricCode.EBIT.value)
    fin_cost = current.get_value(MetricCode.FINANCE_COST.value)
    pat = current.get_value(MetricCode.PROFIT_AFTER_PAT.value)
    ocf = current.get_value(MetricCode.OPERATING_CASH_FLOW.value)
    capex = current.get_value(MetricCode.CAPITAL_EXPENDITURE.value)
    principal_due = current.get_value(MetricCode.PRINCIPAL_DUE.value)
    interest_due = current.get_value(MetricCode.INTEREST_DUE.value)

    ebitda, ebitda_prov, ebitda_missing, ebitda_warnings = _resolve_ebitda(current)
    total_debt, debt_missing = _resolve_total_debt(current)

    # 1. Current ratio
    f_cr = "current_assets / current_liabilities"
    if ca is None or cl is None:
        m = [c for c, v in [("current_assets", ca), ("current_liabilities", cl)] if v is None]
        results["current_ratio"] = _missing_result("current_ratio", "x", f_cr, m)
    elif cl == 0:
        results["current_ratio"] = MetricResult(
            metric_code="current_ratio",
            value=None,
            unit="x",
            status=CalculationStatus.NOT_CALCULABLE,
            formula_description=f_cr,
            warnings=["Denominator current_liabilities is zero."],
        )
    else:
        results["current_ratio"] = MetricResult(
            metric_code="current_ratio",
            value=_q_ratio(ca / cl),
            unit="x",
            status=CalculationStatus.OK,
            formula_description=f_cr,
            input_references={
                "current_assets": str(ca),
                "current_liabilities": str(cl),
            },
        )

    # 2. Quick ratio
    f_qr = "(current_assets - inventories) / current_liabilities"
    if ca is None or inv is None or cl is None:
        m = [
            c
            for c, v in [
                ("current_assets", ca),
                ("inventories", inv),
                ("current_liabilities", cl),
            ]
            if v is None
        ]
        results["quick_ratio"] = _missing_result("quick_ratio", "x", f_qr, m)
    elif cl == 0:
        results["quick_ratio"] = MetricResult(
            metric_code="quick_ratio",
            value=None,
            unit="x",
            status=CalculationStatus.NOT_CALCULABLE,
            formula_description=f_qr,
            warnings=["Denominator current_liabilities is zero."],
        )
    else:
        results["quick_ratio"] = MetricResult(
            metric_code="quick_ratio",
            value=_q_ratio((ca - inv) / cl),
            unit="x",
            status=CalculationStatus.OK,
            formula_description=f_qr,
            input_references={
                "current_assets": str(ca),
                "inventories": str(inv),
                "current_liabilities": str(cl),
            },
        )

    # 3. Debt-to-equity
    f_dte = "(short_term_borrowings + long_term_borrowings) / total_equity"
    if total_debt is None or equity is None:
        m = list(debt_missing) + (["total_equity"] if equity is None else [])
        results["debt_to_equity"] = _missing_result("debt_to_equity", "x", f_dte, m)
    elif equity == 0:
        results["debt_to_equity"] = MetricResult(
            metric_code="debt_to_equity",
            value=None,
            unit="x",
            status=CalculationStatus.NOT_CALCULABLE,
            formula_description=f_dte,
            warnings=["Denominator total_equity is zero."],
        )
    elif equity < 0:
        results["debt_to_equity"] = MetricResult(
            metric_code="debt_to_equity",
            value=None,
            unit="x",
            status=CalculationStatus.NOT_MEANINGFUL,
            formula_description=f_dte,
            input_references={"total_debt": str(total_debt), "total_equity": str(equity)},
            warnings=["Negative total_equity; debt-to-equity ratio is not meaningful."],
        )
    else:
        results["debt_to_equity"] = MetricResult(
            metric_code="debt_to_equity",
            value=_q_ratio(total_debt / equity),
            unit="x",
            status=CalculationStatus.OK,
            formula_description=f_dte,
            input_references={"total_debt": str(total_debt), "total_equity": str(equity)},
        )

    # 4. Net debt
    f_nd = "(short_term_borrowings + long_term_borrowings) - cash_and_equivalents"
    if total_debt is None or cash is None:
        m = list(debt_missing) + (["cash_and_equivalents"] if cash is None else [])
        results["net_debt"] = _missing_result("net_debt", unit_ccy, f_nd, m)
    else:
        results["net_debt"] = MetricResult(
            metric_code="net_debt",
            value=_q_ratio(total_debt - cash),
            unit=unit_ccy,
            status=CalculationStatus.OK,
            formula_description=f_nd,
            input_references={
                "total_debt": str(total_debt),
                "cash_and_equivalents": str(cash),
            },
        )

    # 5. Interest coverage
    f_ic = "ebit / finance_cost"
    if ebit is None or fin_cost is None:
        m = [c for c, v in [("ebit", ebit), ("finance_cost", fin_cost)] if v is None]
        results["interest_coverage"] = _missing_result("interest_coverage", "x", f_ic, m)
    elif fin_cost == 0:
        results["interest_coverage"] = MetricResult(
            metric_code="interest_coverage",
            value=None,
            unit="x",
            status=CalculationStatus.NOT_CALCULABLE,
            formula_description=f_ic,
            warnings=["Denominator finance_cost is zero."],
        )
    else:
        results["interest_coverage"] = MetricResult(
            metric_code="interest_coverage",
            value=_q_ratio(ebit / fin_cost),
            unit="x",
            status=CalculationStatus.OK,
            formula_description=f_ic,
            input_references={"ebit": str(ebit), "finance_cost": str(fin_cost)},
            warnings=[
                "Uses finance_cost, which may include bank charges or non-interest financing fees."
            ],
        )

    # 6. EBITDA margin (%)
    f_ebitda_m = "(ebitda / revenue) * 100"
    if ebitda is None or rev is None:
        m = list(ebitda_missing) + (["revenue"] if rev is None else [])
        results["ebitda_margin"] = _missing_result("ebitda_margin", "%", f_ebitda_m, m)
    elif rev == 0:
        results["ebitda_margin"] = MetricResult(
            metric_code="ebitda_margin",
            value=None,
            unit="%",
            status=CalculationStatus.NOT_CALCULABLE,
            formula_description=f_ebitda_m,
            warnings=["Denominator revenue is zero."] + ebitda_warnings,
        )
    else:
        results["ebitda_margin"] = MetricResult(
            metric_code="ebitda_margin",
            value=_q_pct((ebitda / rev) * HUNDRED),
            unit="%",
            status=CalculationStatus.OK,
            formula_description=f_ebitda_m,
            input_references={
                "ebitda": f"{ebitda} ({ebitda_prov})",
                "revenue": str(rev),
            },
            warnings=list(ebitda_warnings),
        )

    # 7. EBIT margin (%)
    f_ebit_m = "(ebit / revenue) * 100"
    if ebit is None or rev is None:
        m = [c for c, v in [("ebit", ebit), ("revenue", rev)] if v is None]
        results["ebit_margin"] = _missing_result("ebit_margin", "%", f_ebit_m, m)
    elif rev == 0:
        results["ebit_margin"] = MetricResult(
            metric_code="ebit_margin",
            value=None,
            unit="%",
            status=CalculationStatus.NOT_CALCULABLE,
            formula_description=f_ebit_m,
            warnings=["Denominator revenue is zero."],
        )
    else:
        results["ebit_margin"] = MetricResult(
            metric_code="ebit_margin",
            value=_q_pct((ebit / rev) * HUNDRED),
            unit="%",
            status=CalculationStatus.OK,
            formula_description=f_ebit_m,
            input_references={"ebit": str(ebit), "revenue": str(rev)},
        )

    # 8. Net profit margin (%)
    f_npm = "(profit_after_tax / revenue) * 100"
    if pat is None or rev is None:
        m = [c for c, v in [("profit_after_tax", pat), ("revenue", rev)] if v is None]
        results["net_profit_margin"] = _missing_result("net_profit_margin", "%", f_npm, m)
    elif rev == 0:
        results["net_profit_margin"] = MetricResult(
            metric_code="net_profit_margin",
            value=None,
            unit="%",
            status=CalculationStatus.NOT_CALCULABLE,
            formula_description=f_npm,
            warnings=["Denominator revenue is zero."],
        )
    else:
        results["net_profit_margin"] = MetricResult(
            metric_code="net_profit_margin",
            value=_q_pct((pat / rev) * HUNDRED),
            unit="%",
            status=CalculationStatus.OK,
            formula_description=f_npm,
            input_references={"profit_after_tax": str(pat), "revenue": str(rev)},
        )

    # 9. Revenue growth (%) & 10. EBITDA growth (%)
    f_rg = "((current_revenue - prior_revenue) / prior_revenue) * 100"
    f_eg = "((current_ebitda - prior_ebitda) / prior_ebitda) * 100"
    if prior is None:
        results["revenue_growth"] = _missing_result(
            "revenue_growth", "%", f_rg, ["prior_statement"]
        )
        results["ebitda_growth"] = _missing_result("ebitda_growth", "%", f_eg, ["prior_statement"])
    else:
        comparable, comp_warnings = _periods_comparable(current, prior)
        if not comparable:
            results["revenue_growth"] = MetricResult(
                metric_code="revenue_growth",
                value=None,
                unit="%",
                status=CalculationStatus.NOT_MEANINGFUL,
                formula_description=f_rg,
                warnings=comp_warnings,
            )
            results["ebitda_growth"] = MetricResult(
                metric_code="ebitda_growth",
                value=None,
                unit="%",
                status=CalculationStatus.NOT_MEANINGFUL,
                formula_description=f_eg,
                warnings=comp_warnings,
            )
        else:
            prior_rev = prior.get_value(MetricCode.REVENUE.value)
            if rev is None or prior_rev is None:
                m = []
                if rev is None:
                    m.append("current.revenue")
                if prior_rev is None:
                    m.append("prior.revenue")
                results["revenue_growth"] = _missing_result("revenue_growth", "%", f_rg, m)
            elif prior_rev == 0:
                results["revenue_growth"] = MetricResult(
                    metric_code="revenue_growth",
                    value=None,
                    unit="%",
                    status=CalculationStatus.NOT_CALCULABLE,
                    formula_description=f_rg,
                    warnings=["Prior period revenue is zero."],
                )
            else:
                results["revenue_growth"] = MetricResult(
                    metric_code="revenue_growth",
                    value=_q_pct(((rev - prior_rev) / prior_rev) * HUNDRED),
                    unit="%",
                    status=CalculationStatus.OK,
                    formula_description=f_rg,
                    input_references={
                        "current_revenue": str(rev),
                        "prior_revenue": str(prior_rev),
                    },
                )

            p_ebitda, p_prov, p_missing, p_warnings = _resolve_ebitda(prior)
            if ebitda is None or p_ebitda is None:
                m = [f"current.{x}" for x in ebitda_missing] + [f"prior.{x}" for x in p_missing]
                results["ebitda_growth"] = _missing_result("ebitda_growth", "%", f_eg, m)
            elif p_ebitda == 0:
                results["ebitda_growth"] = MetricResult(
                    metric_code="ebitda_growth",
                    value=None,
                    unit="%",
                    status=CalculationStatus.NOT_CALCULABLE,
                    formula_description=f_eg,
                    warnings=["Prior period EBITDA is zero."],
                )
            elif p_ebitda < 0:
                results["ebitda_growth"] = MetricResult(
                    metric_code="ebitda_growth",
                    value=None,
                    unit="%",
                    status=CalculationStatus.NOT_MEANINGFUL,
                    formula_description=f_eg,
                    warnings=[
                        "Prior period EBITDA is negative; percentage growth is not meaningful."
                    ],
                )
            else:
                results["ebitda_growth"] = MetricResult(
                    metric_code="ebitda_growth",
                    value=_q_pct(((ebitda - p_ebitda) / p_ebitda) * HUNDRED),
                    unit="%",
                    status=CalculationStatus.OK,
                    formula_description=f_eg,
                    input_references={
                        "current_ebitda": f"{ebitda} ({ebitda_prov})",
                        "prior_ebitda": f"{p_ebitda} ({p_prov})",
                    },
                    warnings=ebitda_warnings + p_warnings,
                )

    # 11. Operating cash flow to total debt
    f_ocf_debt = "operating_cash_flow / (short_term_borrowings + long_term_borrowings)"
    if ocf is None or total_debt is None:
        m = (["operating_cash_flow"] if ocf is None else []) + list(debt_missing)
        results["ocf_to_total_debt"] = _missing_result("ocf_to_total_debt", "x", f_ocf_debt, m)
    elif total_debt == 0:
        results["ocf_to_total_debt"] = MetricResult(
            metric_code="ocf_to_total_debt",
            value=None,
            unit="x",
            status=CalculationStatus.NOT_CALCULABLE,
            formula_description=f_ocf_debt,
            warnings=["Total debt is zero."],
        )
    else:
        warns = ["Operating cash flow is negative."] if ocf < 0 else []
        results["ocf_to_total_debt"] = MetricResult(
            metric_code="ocf_to_total_debt",
            value=_q_ratio(ocf / total_debt),
            unit="x",
            status=CalculationStatus.OK,
            formula_description=f_ocf_debt,
            input_references={"operating_cash_flow": str(ocf), "total_debt": str(total_debt)},
            warnings=warns,
        )

    # 12. DSCR
    f_dscr = "operating_cash_flow / (principal_due + interest_due)"
    if principal_due is None or interest_due is None:
        m = [
            c
            for c, v in [("principal_due", principal_due), ("interest_due", interest_due)]
            if v is None
        ]
        if ocf is None:
            m.insert(0, "operating_cash_flow")
        results["dscr"] = _missing_result("dscr", "x", f_dscr, m)
    else:
        debt_service = principal_due + interest_due
        if debt_service == 0:
            results["dscr"] = MetricResult(
                metric_code="dscr",
                value=None,
                unit="x",
                status=CalculationStatus.NOT_CALCULABLE,
                formula_description=f_dscr,
                warnings=["Total debt service (principal_due + interest_due) is zero."],
            )
        elif ocf is not None:
            results["dscr"] = MetricResult(
                metric_code="dscr",
                value=_q_ratio(ocf / debt_service),
                unit="x",
                status=CalculationStatus.OK,
                formula_description=f_dscr,
                input_references={
                    "cfads_operating_cash_flow": str(ocf),
                    "principal_due": str(principal_due),
                    "interest_due": str(interest_due),
                },
            )
        elif ebitda is not None:
            results["dscr"] = MetricResult(
                metric_code="dscr",
                value=_q_ratio(ebitda / debt_service),
                unit="x",
                status=CalculationStatus.OK,
                formula_description="ebitda [proxy] / (principal_due + interest_due)",
                input_references={
                    "cfads_ebitda_proxy": f"{ebitda} ({ebitda_prov})",
                    "principal_due": str(principal_due),
                    "interest_due": str(interest_due),
                },
                warnings=[
                    "CFADS approximated using EBITDA proxy because operating_cash_flow is missing."
                ]
                + ebitda_warnings,
            )
        else:
            results["dscr"] = _missing_result("dscr", "x", f_dscr, ["operating_cash_flow"])

    # 13. Free cash flow
    f_fcf = "operating_cash_flow - abs(capital_expenditure)"
    if ocf is None or capex is None:
        m = [
            c
            for c, v in [("operating_cash_flow", ocf), ("capital_expenditure", capex)]
            if v is None
        ]
        results["free_cash_flow"] = _missing_result("free_cash_flow", unit_ccy, f_fcf, m)
    else:
        fcf_warnings: list[str] = []
        norm_capex = capex
        if capex < 0:
            norm_capex = abs(capex)
            fcf_warnings.append(
                "Negative capital_expenditure normalised to positive cash outflow magnitude."
            )
        results["free_cash_flow"] = MetricResult(
            metric_code="free_cash_flow",
            value=_q_ratio(ocf - norm_capex),
            unit=unit_ccy,
            status=CalculationStatus.OK,
            formula_description=f_fcf,
            input_references={
                "operating_cash_flow": str(ocf),
                "capital_expenditure_normalised": str(norm_capex),
            },
            warnings=fcf_warnings,
        )

    return results


def statement_from_orm(stmt_orm) -> FinancialStatementInput:
    """Convert an ORM FinancialStatement into a pure domain FinancialStatementInput."""
    from app.domain.enums import StatementBasis, UnitScale

    items = {
        li.metric_code: LineItemInput(
            metric_code=li.metric_code,
            amount=li.amount,
            is_missing=li.is_missing,
            is_derived=li.is_derived,
            derivation_formula=li.derivation_formula,
            notes=li.notes,
        )
        for li in stmt_orm.line_items
    }
    return FinancialStatementInput(
        statement_id=str(stmt_orm.id),
        borrower_id=str(stmt_orm.borrower_id),
        period_start=stmt_orm.period_start,
        period_end=stmt_orm.period_end,
        fiscal_year_label=stmt_orm.fiscal_year_label,
        statement_basis=StatementBasis(stmt_orm.statement_basis),
        currency=stmt_orm.currency,
        unit_scale=UnitScale(stmt_orm.unit_scale),
        items=items,
    )
