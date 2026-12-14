"""Pure domain entities independent of SQLAlchemy and FastAPI."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from app.domain.enums import StatementBasis, UnitScale
from app.domain.value_objects import LineItemInput


@dataclass(frozen=True)
class FinancialStatementInput:
    """In-memory financial statement representation for pure calculations."""

    statement_id: str
    borrower_id: str
    period_start: date
    period_end: date
    fiscal_year_label: str
    statement_basis: StatementBasis
    currency: str
    unit_scale: UnitScale
    items: dict[str, LineItemInput] = field(default_factory=dict)

    @property
    def period_days(self) -> int:
        """Number of calendar days covered by the statement."""
        return (self.period_end - self.period_start).days + 1

    def get_value(self, code: str) -> Decimal | None:
        """Return the Decimal amount if present and not marked missing, else None."""
        item = self.items.get(code)
        if item is None or item.is_missing:
            return None
        return item.amount
