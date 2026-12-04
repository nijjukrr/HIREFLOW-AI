from datetime import UTC, datetime

import pytest

from backend.app.evaluations.benchmark import (
    BenchmarkEmbedding,
    load_gold_set,
    run_synthetic_benchmark,
)
from backend.app.evaluations.model_comparison import run_model_comparison


def test_synthetic_reference_set_quality_metrics():
    metrics = run_synthetic_benchmark()
    assert metrics["benchmark_version"] == "evaluation-gold-v1"
    assert metrics["embedding_model"] == "synthetic-concept-embedding-v1"
    assert metrics["case_count"] == 20
    assert metrics["accuracy"] == 1.0
    assert metrics["macro_f1"] == 1.0
    assert metrics["human_verification_recall"] == 1.0
    assert metrics["evidence_support_rate"] == 1.0
    assert metrics["unsupported_claim_rate"] == 0.0
    assert metrics["reproducibility_rate"] == 1.0
    assert metrics["retrieval"]["overall"] == {
        "precision": 0.8421,
        "recall": 1.0,
        "f1": 0.9143,
        "tp": 16,
        "fp": 3,
        "fn": 0,
    }
    for match_type in ("exact", "related", "semantic"):
        assert metrics["retrieval"][match_type]["f1"] == 1.0


def test_gold_set_is_synthetic_versioned_and_covers_quality_boundaries():
    dataset = load_gold_set()
    serialized = str(dataset).casefold()

    assert dataset["version"] == "evaluation-gold-v1"
    assert len(dataset["cases"]) == 20
    assert "synthetic" in dataset["license"].casefold()
    assert "@" not in serialized
    assert {case["expected_state"] for case in dataset["cases"]} == {
        "demonstrated",
        "partially_demonstrated",
        "not_evidenced",
        "requires_human_verification",
    }
    assert any(
        "not " in span["snippet"].casefold()
        for case in dataset["cases"]
        for span in case["spans"]
    )
    assert any(len(case["spans"]) > 1 for case in dataset["cases"])


def test_model_comparison_records_reproducible_provider_metadata():
    executed_at = datetime(2026, 12, 4, 8, 30, tzinfo=UTC)
    report = run_model_comparison(
        {"fixture-a": BenchmarkEmbedding(), "fixture-b": BenchmarkEmbedding()},
        executed_at=executed_at,
    )

    assert report["comparison_version"] == "embedding-comparison-v1"
    assert report["dataset_version"] == "evaluation-gold-v1"
    assert report["executed_at"] == "2026-12-04T08:30:00+00:00"
    assert set(report["results"]) == {"fixture-a", "fixture-b"}
    assert all(result["case_count"] == 20 for result in report["results"].values())
    assert "real-world hiring accuracy" in report["interpretation"]


def test_model_comparison_requires_multiple_explicit_providers():
    with pytest.raises(ValueError, match="At least two"):
        run_model_comparison({"only": BenchmarkEmbedding()})
