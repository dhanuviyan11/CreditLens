"""Controlled domain enumerations for CreditLens."""

from enum import StrEnum


class IndustryCode(StrEnum):
    """Controlled industry categories."""

    MANUFACTURING = "MANUFACTURING"
    IT_SERVICES = "IT_SERVICES"
    RETAIL = "RETAIL"
    INFRASTRUCTURE = "INFRASTRUCTURE"
    HEALTHCARE = "HEALTHCARE"
    ENERGY = "ENERGY"
    LOGISTICS = "LOGISTICS"
    OTHER = "OTHER"


class StatementBasis(StrEnum):
    """Accounting consolidation basis."""

    STANDALONE = "standalone"
    CONSOLIDATED = "consolidated"


class UnitScale(StrEnum):
    """Explicit monetary unit scale for financial statements."""

    UNITS = "units"
    THOUSANDS = "thousands"
    MILLIONS = "millions"
    CRORES = "crores"


class SourceType(StrEnum):
    """Provenance of financial statement data."""

    SYNTHETIC = "synthetic"
    MANUAL = "manual"
    IMPORT = "import"


class StatementStatus(StrEnum):
    """Lifecycle status of a financial statement."""

    DRAFT = "draft"
    FINAL = "final"
    SUPERSEDED = "superseded"


class MetricCode(StrEnum):
    """Controlled standard financial line-item metric catalogue."""

    REVENUE = "revenue"
    OTHER_INCOME = "other_income"
    COST_OF_GOODS_SOLD = "cost_of_goods_sold"
    OPERATING_EXPENSES = "operating_expenses"
    EBITDA = "ebitda"
    DEPRECIATION_AMORTISATION = "depreciation_amortisation"
    EBIT = "ebit"
    FINANCE_COST = "finance_cost"
    PROFIT_BEFORE_TAX = "profit_before_tax"
    TAX_EXPENSE = "tax_expense"
    PROFIT_AFTER_PAT = "profit_after_tax"
    CURRENT_ASSETS = "current_assets"
    CASH_AND_EQUIVALENTS = "cash_and_equivalents"
    INVENTORIES = "inventories"
    TRADE_RECEIVABLES = "trade_receivables"
    CURRENT_LIABILITIES = "current_liabilities"
    TOTAL_ASSETS = "total_assets"
    TOTAL_EQUITY = "total_equity"
    SHORT_TERM_BORROWINGS = "short_term_borrowings"
    LONG_TERM_BORROWINGS = "long_term_borrowings"
    TRADE_PAYABLES = "trade_payables"
    OPERATING_CASH_FLOW = "operating_cash_flow"
    CAPITAL_EXPENDITURE = "capital_expenditure"
    PRINCIPAL_DUE = "principal_due"
    INTEREST_DUE = "interest_due"


class FacilityType(StrEnum):
    """Loan facility classifications."""

    TERM_LOAN = "term_loan"
    REVOLVING_CREDIT = "revolving_credit"
    WORKING_CAPITAL = "working_capital"
    OVERDRAFT = "overdraft"
    LETTER_OF_CREDIT = "letter_of_credit"


class CalculationStatus(StrEnum):
    """Outcome status for a computed financial metric."""

    OK = "ok"
    MISSING_INPUT = "missing_input"
    NOT_CALCULABLE = "not_calculable"
    NOT_MEANINGFUL = "not_meaningful"


class AssessmentStatus(StrEnum):
    """Overall credit assessment status."""

    COMPLETE = "complete"
    INCOMPLETE = "incomplete"


class RiskBand(StrEnum):
    """Illustrative scorecard risk bands (not bank policy or PD)."""

    LOW = "LOW"
    MODERATE = "MODERATE"
    ELEVATED = "ELEVATED"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"
    INCOMPLETE = "INCOMPLETE"


class ReasonImpact(StrEnum):
    """Directional impact of an assessment reason."""

    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"
