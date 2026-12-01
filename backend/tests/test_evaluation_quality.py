from backend.app.evaluations.benchmark import run_synthetic_benchmark


def test_synthetic_reference_set_quality_metrics():
    metrics = run_synthetic_benchmark()
    assert metrics == {
        "case_count": 8,
        "accuracy": 1.0,
        "macro_precision": 1.0,
        "macro_recall": 1.0,
        "evidence_support_rate": 1.0,
        "unsupported_claim_rate": 0.0,
    }
