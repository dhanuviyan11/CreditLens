"""Repository for stress scenarios and stress test results."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.models.stress_test import StressScenario, StressTestResult
from app.repositories.assessment_repo import AssessmentRepository
from app.repositories.audit_repo import record_audit_event
from app.repositories.borrower_repo import BorrowerRepository
from app.repositories.statement_repo import StatementRepository
from app.schemas.stress_test import StressTestRequest
from app.services.financial_metrics import statement_from_orm
from app.services.stress_testing import StressScenarioConfig, run_stress_test


class StressTestRepository:
    """Data access and orchestration for stress testing."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def run_and_persist(
        self,
        assessment_id: uuid.UUID,
        payload: StressTestRequest,
        *,
        actor: str = "system",
    ) -> StressTestResult:
        assessment = AssessmentRepository(self.db).get_by_id(assessment_id)
        if assessment is None:
            raise NotFoundError("CreditAssessment", assessment_id)

        borrower = BorrowerRepository(self.db).get_by_id(assessment.borrower_id)
        stmt_repo = StatementRepository(self.db)
        current_stmt = stmt_repo.get_by_id(assessment.statement_id)
        assert current_stmt is not None
        prior_stmt = (
            stmt_repo.get_by_id(assessment.prior_statement_id)
            if assessment.prior_statement_id
            else None
        )

        scenario_cfg = StressScenarioConfig(
            name=payload.scenario_name,
            description=payload.description,
            revenue_shock_pct=payload.revenue_shock_pct,
            operating_cost_shock_pct=payload.operating_cost_shock_pct,
            interest_rate_shock_bps=payload.interest_rate_shock_bps,
            receivables_delay_days=payload.receivables_delay_days,
        )

        scenario = self.db.scalar(
            select(StressScenario).where(StressScenario.name == scenario_cfg.name)
        )
        if scenario is None:
            scenario = StressScenario(
                name=scenario_cfg.name,
                description=scenario_cfg.description,
                configuration=scenario_cfg.to_dict(),
            )
            self.db.add(scenario)
            self.db.flush()

        comparison = run_stress_test(
            statement_from_orm(current_stmt),
            scenario_cfg,
            prior_stmt=statement_from_orm(prior_stmt) if prior_stmt else None,
            industry_code=borrower.industry_code if borrower else None,
        )
        stressed_payload = dict(comparison.stressed_metrics)
        stressed_payload["warnings"] = comparison.warnings
        stressed_payload["scenario"] = scenario_cfg.to_dict()

        result = StressTestResult(
            assessment_id=assessment.id,
            scenario_id=scenario.id,
            baseline_metrics=comparison.baseline_metrics,
            stressed_metrics=stressed_payload,
        )
        self.db.add(result)
        self.db.flush()
        record_audit_event(
            self.db,
            entity_type="stress_test_result",
            entity_id=result.id,
            action="created",
            actor=actor,
            after_state={
                "assessment_id": str(assessment.id),
                "scenario_name": scenario.name,
                "baseline_risk_band": comparison.baseline_risk_band,
                "stressed_risk_band": comparison.stressed_risk_band,
            },
        )
        self.db.commit()
        self.db.refresh(result)
        return result

    def get_by_id(self, result_id: uuid.UUID) -> StressTestResult | None:
        return self.db.get(StressTestResult, result_id)
