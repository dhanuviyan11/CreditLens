"""Unit tests for the optional experimental PD research pipeline."""

from app.ml.pd_model import (
    FEATURE_COLUMNS,
    generate_synthetic_research_dataset,
    train_experimental_pd_model,
)


def test_experimental_pd_pipeline_time_aware_and_reproducible() -> None:
    df = generate_synthetic_research_dataset(n_samples=600, random_seed=42)
    assert bool(df["is_synthetic"].all())

    art1 = train_experimental_pd_model(df, random_seed=42)
    art2 = train_experimental_pd_model(df, random_seed=42)

    assert art1.evaluation_metrics == art2.evaluation_metrics
    assert 0.5 < art1.evaluation_metrics["roc_auc"] <= 1.0
    assert 0.0 <= art1.evaluation_metrics["brier_score"] <= 1.0
    assert art1.evaluation_metrics["pr_auc"] > 0.0
    assert len(art1.evaluation_metrics["confusion_matrix"]) == 2
    assert "EXPERIMENTAL" in art1.warning

    preds = art1.predict_experimental_pd(df[FEATURE_COLUMNS].head(3))
    assert len(preds) == 3
    assert all(p["is_experimental"] is True for p in preds)
    assert all(0.0 <= p["experimental_pd"] <= 1.0 for p in preds)
