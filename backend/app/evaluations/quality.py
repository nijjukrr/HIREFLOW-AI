from collections import defaultdict
from dataclasses import dataclass

from backend.app.db.models import EvidenceState


@dataclass(frozen=True)
class LabeledObservation:
    expected: EvidenceState
    predicted: EvidenceState
    positive_claim_supported: bool | None = None


def classification_metrics(observations: list[LabeledObservation]) -> dict[str, float | int]:
    """Measure state classification and evidence support on a labeled reference set."""
    if not observations:
        raise ValueError("At least one labeled observation is required")
    states = list(EvidenceState)
    true_positive: dict[EvidenceState, int] = defaultdict(int)
    false_positive: dict[EvidenceState, int] = defaultdict(int)
    false_negative: dict[EvidenceState, int] = defaultdict(int)
    for item in observations:
        if item.predicted == item.expected:
            true_positive[item.expected] += 1
        else:
            false_positive[item.predicted] += 1
            false_negative[item.expected] += 1
    precisions = [
        true_positive[state] / (true_positive[state] + false_positive[state])
        if true_positive[state] + false_positive[state]
        else 0.0
        for state in states
    ]
    recalls = [
        true_positive[state] / (true_positive[state] + false_negative[state])
        if true_positive[state] + false_negative[state]
        else 0.0
        for state in states
    ]
    f1_scores = [
        2 * precision * recall / (precision + recall) if precision + recall else 0.0
        for precision, recall in zip(precisions, recalls, strict=True)
    ]
    claimed = [item for item in observations if item.positive_claim_supported is not None]
    supported = sum(item.positive_claim_supported is True for item in claimed)
    verification_expected = [
        item for item in observations if item.expected == EvidenceState.requires_human_verification
    ]
    verification_found = sum(
        item.predicted == EvidenceState.requires_human_verification
        for item in verification_expected
    )
    return {
        "case_count": len(observations),
        "accuracy": round(
            sum(item.expected == item.predicted for item in observations) / len(observations), 4
        ),
        "macro_precision": round(sum(precisions) / len(states), 4),
        "macro_recall": round(sum(recalls) / len(states), 4),
        "macro_f1": round(sum(f1_scores) / len(states), 4),
        "human_verification_recall": round(
            verification_found / len(verification_expected), 4
        )
        if verification_expected
        else 1.0,
        "evidence_support_rate": round(supported / len(claimed), 4) if claimed else 1.0,
        "unsupported_claim_rate": round((len(claimed) - supported) / len(claimed), 4)
        if claimed
        else 0.0,
    }
