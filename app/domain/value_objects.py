"""Pure domain value objects."""

from dataclasses import dataclass, field
from decimal import Decimal

from app.domain.enums import CalculationStatus


@dataclass(frozen=True)
class LineItemInput:
    """Normalised line-item input for pure domain calculations."""

    metric_code: str
    amount: Decimal | None
    is_missing: bool = False
    is_derived: bool = False
    derivation_formula: str | None = None
    notes: str | None = None


@dataclass(frozen=True)
class MetricResult:
    """Structured result of a single financial metric calculation."""

    metric_code: str
    value: Decimal | None
    unit: str
    status: CalculationStatus
    formula_description: str
    input_references: dict[str, str] = field(default_factory=dict)
    missing_inputs: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
