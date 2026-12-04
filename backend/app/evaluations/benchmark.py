import hashlib
import json
import math
from importlib.resources import files
from typing import Any

from backend.app.db.models import (
    CriterionCategory,
    EvaluationCriterion,
    EvidenceSpan,
    EvidenceState,
)
from backend.app.evaluations.embedding import EmbeddingProvider
from backend.app.evaluations.engine import decide_assessment
from backend.app.evaluations.quality import LabeledObservation, classification_metrics
from backend.app.evaluations.retrieval import EvidenceRetriever

BENCHMARK_VERSION = "evaluation-gold-v1"
SEMANTIC_CONCEPTS = (
    ("distributed", "resilient", "regional", "fault tolerant"),
    ("cloud", "aws", "amazon web services", "cloud infrastructure"),
    ("machine learning", "predictive model", "model training", "ml"),
    ("containers", "kubernetes", "orchestration", "container workloads"),
)


class BenchmarkEmbedding:
    """Deterministic semantic fixture used only for reproducible benchmark plumbing."""

    model_id = "synthetic-concept-embedding-v1"
    dimensions = 384

    def _embed(self, text: str) -> list[float]:
        lowered = text.casefold()
        vector = [0.0] * self.dimensions
        for index, terms in enumerate(SEMANTIC_CONCEPTS):
            if any(term in lowered for term in terms):
                vector[index] = 1.0
        if not any(vector):
            digest = hashlib.blake2b(lowered.encode(), digest_size=4).digest()
            vector[32 + int.from_bytes(digest, "big") % (self.dimensions - 32)] = 1.0
        magnitude = math.sqrt(sum(value * value for value in vector))
        return [value / magnitude for value in vector]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    def embed_document(self, text: str) -> list[float]:
        return self._embed(text)

    def embed(self, text: str) -> list[float]:
        return self.embed_document(text)


class _SyntheticSession:
    def __init__(self, spans: list[EvidenceSpan]):
        self.spans = spans

    def scalars(self, _statement: object) -> list[EvidenceSpan]:
        return self.spans


def load_gold_set() -> dict[str, Any]:
    resource = files("backend.app.evaluations.data").joinpath("evaluation_gold_v1.json")
    return json.loads(resource.read_text(encoding="utf-8"))


def _criterion(case: dict[str, Any]) -> EvaluationCriterion:
    return EvaluationCriterion(
        organization_id="synthetic-org",
        configuration_id="synthetic-config",
        criterion_key=case["id"],
        name=case["name"],
        description=case["description"],
        category=CriterionCategory(case["category"]),
        weight=100,
        is_required=True,
        terms=case["terms"],
        related_terms=case.get("related_terms", []),
        minimum_years=case.get("minimum_years"),
    )


def _spans(case: dict[str, Any]) -> list[EvidenceSpan]:
    return [
        EvidenceSpan(
            id=span["id"],
            organization_id="synthetic-org",
            resume_version_id=case["id"],
            profile_id="synthetic-profile",
            field_path=span["field_path"],
            page_number=span["page_number"],
            snippet=span["snippet"],
            start_offset=0,
            end_offset=len(span["snippet"]),
            uncertainty=span.get("uncertainty", 0.1),
        )
        for span in case["spans"]
    ]


def run_benchmark(
    embeddings: EmbeddingProvider, dataset: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Run one explicit embedding provider against the versioned decision benchmark."""
    dataset = dataset or load_gold_set()
    retriever = EvidenceRetriever(embeddings)
    observations: list[LabeledObservation] = []
    retrieval_counts = {
        name: {"tp": 0, "fp": 0, "fn": 0}
        for name in ("overall", "exact", "related", "semantic")
    }
    reproducible = 0

    for case in dataset["cases"]:
        criterion = _criterion(case)
        session = _SyntheticSession(_spans(case))
        arguments = {
            "organization_id": "synthetic-org",
            "resume_version_id": case["id"],
            "category": criterion.category,
            "description": criterion.description,
            "terms": criterion.terms,
            "related_terms": criterion.related_terms,
        }
        retrieved = retriever.retrieve(session, **arguments)  # type: ignore[arg-type]
        repeated = retriever.retrieve(session, **arguments)  # type: ignore[arg-type]
        if [(item.span.id, item.match_type) for item in retrieved] == [
            (item.span.id, item.match_type) for item in repeated
        ]:
            reproducible += 1

        expected_by_id = case["expected_evidence"]
        predicted_by_id = {item.span.id: item.match_type for item in retrieved}
        for group in retrieval_counts:
            expected = {
                span_id
                for span_id, match_type in expected_by_id.items()
                if group == "overall" or match_type == group
            }
            predicted = {
                span_id
                for span_id, match_type in predicted_by_id.items()
                if group == "overall" or match_type == group
            }
            retrieval_counts[group]["tp"] += len(expected & predicted)
            retrieval_counts[group]["fp"] += len(predicted - expected)
            retrieval_counts[group]["fn"] += len(expected - predicted)

        decision = decide_assessment(criterion, retrieved)
        expected_state = EvidenceState(case["expected_state"])
        positive = decision.state in {
            EvidenceState.demonstrated,
            EvidenceState.partially_demonstrated,
        }
        observations.append(
            LabeledObservation(
                expected=expected_state,
                predicted=decision.state,
                positive_claim_supported=(
                    bool(set(expected_by_id) & set(predicted_by_id)) if positive else None
                ),
            )
        )

    metrics: dict[str, Any] = classification_metrics(observations)
    metrics["benchmark_version"] = dataset["version"]
    metrics["embedding_model"] = embeddings.model_id
    metrics["reproducibility_rate"] = round(reproducible / len(dataset["cases"]), 4)
    metrics["retrieval"] = {}
    for group, counts in retrieval_counts.items():
        denominator = counts["tp"] + counts["fp"]
        precision = counts["tp"] / denominator if denominator else 1.0
        denominator = counts["tp"] + counts["fn"]
        recall = counts["tp"] / denominator if denominator else 1.0
        metrics["retrieval"][group] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(2 * precision * recall / (precision + recall), 4)
            if precision + recall
            else 0.0,
            **counts,
        }
    return metrics


def run_synthetic_benchmark() -> dict[str, Any]:
    """Run deterministic fixtures through retrieval and the real decision engine."""
    return run_benchmark(BenchmarkEmbedding())


if __name__ == "__main__":
    print(json.dumps(run_synthetic_benchmark(), indent=2, sort_keys=True))
