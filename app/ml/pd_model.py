"""Experimental logistic regression PD research pipeline.

WARNING: This module is strictly for educational pipeline demonstration on
clearly labelled synthetic datasets. Synthetic default labels cannot establish
real-world predictive validity. Predictions are experimental and non-production.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.ml.evaluation import evaluate_pd_predictions, report_to_dict

FEATURE_COLUMNS = [
    "current_ratio",
    "debt_to_equity",
    "interest_coverage",
    "ebitda_margin",
    "ocf_to_total_debt",
]

EXPERIMENTAL_WARNING = (
    "EXPERIMENTAL / NON-PRODUCTION: Trained on synthetic research labels. "
    "Cannot establish real-world predictive validity."
)


@dataclass(frozen=True)
class PDModelArtifact:
    """Trained experimental PD pipeline and persisted metadata."""

    model_version: str
    feature_list: list[str]
    target_definition: str
    training_date: str
    dataset_reference: str
    random_seed: int
    pipeline: Pipeline
    evaluation_metrics: dict[str, Any]
    warning: str = EXPERIMENTAL_WARNING

    def predict_experimental_pd(self, features: pd.DataFrame) -> list[dict[str, Any]]:
        """Predict experimental PD probabilities with explicit non-production warning."""
        probs = self.pipeline.predict_proba(features[self.feature_list])[:, 1]
        return [
            {
                "experimental_pd": round(float(p), 6),
                "model_version": self.model_version,
                "is_experimental": True,
                "warning": self.warning,
            }
            for p in probs
        ]


def generate_synthetic_research_dataset(
    *, n_samples: int = 600, random_seed: int = 42
) -> pd.DataFrame:
    """Generate a clearly labelled synthetic dataset with observation dates.

    Target definition (`synthetic_default_12m`):
    Binary synthetic indicator generated from latent distress score + noise
    for pipeline mechanics demonstration only.
    """
    rng = np.random.default_rng(random_seed)
    years = rng.choice([2021, 2022, 2023, 2024], size=n_samples, p=[0.25, 0.25, 0.25, 0.25])
    dates = pd.to_datetime([f"{y}-03-31" for y in years])

    current_ratio = rng.uniform(0.4, 3.0, size=n_samples)
    debt_to_equity = rng.uniform(0.1, 4.5, size=n_samples)
    interest_coverage = rng.uniform(-1.0, 8.0, size=n_samples)
    ebitda_margin = rng.uniform(-5.0, 32.0, size=n_samples)
    ocf_to_total_debt = rng.uniform(-0.2, 0.8, size=n_samples)

    latent = (
        -1.2
        - 0.8 * (current_ratio - 1.3)
        + 0.6 * (debt_to_equity - 1.5)
        - 0.45 * (interest_coverage - 2.0)
        - 0.06 * (ebitda_margin - 12.0)
        - 1.5 * (ocf_to_total_debt - 0.2)
        + rng.normal(0.0, 0.6, size=n_samples)
    )
    prob = 1.0 / (1.0 + np.exp(-latent))
    target = (rng.uniform(0.0, 1.0, size=n_samples) < prob).astype(int)

    return pd.DataFrame(
        {
            "observation_date": dates,
            "is_synthetic": True,
            "current_ratio": current_ratio,
            "debt_to_equity": debt_to_equity,
            "interest_coverage": interest_coverage,
            "ebitda_margin": ebitda_margin,
            "ocf_to_total_debt": ocf_to_total_debt,
            "synthetic_default_12m": target,
        }
    )


def train_experimental_pd_model(
    df: pd.DataFrame,
    *,
    model_version: str = "pd-logreg-exp-v1",
    dataset_reference: str = "synthetic_research_v1",
    target_col: str = "synthetic_default_12m",
    date_col: str = "observation_date",
    cutoff_date: str = "2024-01-01",
    random_seed: int = 42,
) -> PDModelArtifact:
    """Train logistic regression PD pipeline with time-aware split and zero leakage."""
    ordered = df.sort_values(date_col).reset_index(drop=True)
    cutoff = pd.Timestamp(cutoff_date)
    train_df = ordered[ordered[date_col] < cutoff]
    test_df = ordered[ordered[date_col] >= cutoff]
    if train_df.empty or test_df.empty:
        raise ValueError("Time-aware split produced an empty train or test partition")

    X_train = train_df[FEATURE_COLUMNS]
    y_train = train_df[target_col].to_numpy()
    X_test = test_df[FEATURE_COLUMNS]
    y_test = test_df[target_col].to_numpy()

    pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            (
                "classifier",
                LogisticRegression(
                    class_weight="balanced",
                    random_state=random_seed,
                    max_iter=1000,
                ),
            ),
        ]
    )
    pipeline.fit(X_train, y_train)
    y_prob = pipeline.predict_proba(X_test)[:, 1]
    report = evaluate_pd_predictions(y_test, y_prob, threshold=0.5)

    return PDModelArtifact(
        model_version=model_version,
        feature_list=list(FEATURE_COLUMNS),
        target_definition=f"{target_col} (synthetic experimental label)",
        training_date=datetime.now(UTC).isoformat(),
        dataset_reference=dataset_reference,
        random_seed=random_seed,
        pipeline=pipeline,
        evaluation_metrics=report_to_dict(report),
    )
