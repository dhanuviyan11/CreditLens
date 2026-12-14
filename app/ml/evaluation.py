"""Evaluation metrics for experimental PD classification models."""

from dataclasses import dataclass
from typing import Any

import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    roc_auc_score,
)


@dataclass(frozen=True)
class PDEvaluationReport:
    """Comprehensive out-of-sample evaluation report for PD models."""

    roc_auc: float
    pr_auc: float
    brier_score: float
    threshold: float
    confusion_matrix: list[list[int]]
    calibration_bins: list[dict[str, float]]
    positive_rate: float
    sample_count: int


def evaluate_pd_predictions(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    *,
    threshold: float = 0.5,
    n_bins: int = 5,
) -> PDEvaluationReport:
    """Compute ROC-AUC, PR-AUC, Brier score, confusion matrix, and calibration bins."""
    y_pred = (y_prob >= threshold).astype(int)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1]).tolist()
    prob_true, prob_pred = calibration_curve(y_true, y_prob, n_bins=n_bins, strategy="quantile")
    bins = [
        {"mean_predicted_prob": float(p), "observed_frequency": float(t)}
        for t, p in zip(prob_true, prob_pred, strict=True)
    ]
    return PDEvaluationReport(
        roc_auc=float(roc_auc_score(y_true, y_prob)),
        pr_auc=float(average_precision_score(y_true, y_prob)),
        brier_score=float(brier_score_loss(y_true, y_prob)),
        threshold=threshold,
        confusion_matrix=cm,
        calibration_bins=bins,
        positive_rate=float(np.mean(y_true)),
        sample_count=int(len(y_true)),
    )


def report_to_dict(report: PDEvaluationReport) -> dict[str, Any]:
    """Serialize evaluation report to JSON-compatible dictionary."""
    return {
        "roc_auc": round(report.roc_auc, 6),
        "pr_auc": round(report.pr_auc, 6),
        "brier_score": round(report.brier_score, 6),
        "threshold": report.threshold,
        "confusion_matrix": report.confusion_matrix,
        "calibration_bins": report.calibration_bins,
        "positive_rate": round(report.positive_rate, 6),
        "sample_count": report.sample_count,
    }
