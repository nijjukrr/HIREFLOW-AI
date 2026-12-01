from backend.app.db.models import (
    CriterionCategory,
    EvaluationCriterion,
    EvidenceSpan,
    EvidenceState,
)
from backend.app.evaluations.engine import decide_assessment
from backend.app.evaluations.quality import LabeledObservation, classification_metrics
from backend.app.evaluations.retrieval import RetrievedEvidence


def _criterion(
    terms: list[str],
    *,
    category: CriterionCategory = CriterionCategory.skill,
    related_terms: list[str] | None = None,
    minimum_years: float | None = None,
) -> EvaluationCriterion:
    return EvaluationCriterion(
        organization_id="synthetic-org",
        configuration_id="synthetic-config",
        criterion_key="synthetic-criterion",
        name="Synthetic criterion",
        description="A synthetic reference criterion for deterministic regression testing.",
        category=category,
        weight=100,
        is_required=True,
        terms=terms,
        related_terms=related_terms or [],
        minimum_years=minimum_years,
    )


def _evidence(
    snippet: str,
    *,
    field_path: str = "skills.0",
    match_type: str = "exact",
    exact_terms: tuple[str, ...] = (),
    related_terms: tuple[str, ...] = (),
    conflicting: bool = False,
    similarity: float = 0.8,
) -> RetrievedEvidence:
    span = EvidenceSpan(
        organization_id="synthetic-org",
        resume_version_id="synthetic-resume",
        profile_id="synthetic-profile",
        field_path=field_path,
        page_number=1,
        snippet=snippet,
        start_offset=0,
        end_offset=len(snippet),
        uncertainty=0.1,
    )
    return RetrievedEvidence(
        span=span,
        match_type=match_type,
        similarity=similarity,
        exact_terms=exact_terms,
        related_terms=related_terms,
        conflicting=conflicting,
    )


def run_synthetic_benchmark() -> dict[str, float | int]:
    """Run the real rule engine over eight labeled, synthetic reference cases."""
    cases = [
        (
            EvidenceState.demonstrated,
            _criterion(["Python"]),
            [_evidence("Python", exact_terms=("Python",))],
        ),
        (
            EvidenceState.partially_demonstrated,
            _criterion(["PostgreSQL"], related_terms=["SQL"]),
            [_evidence("SQL", match_type="related", related_terms=("SQL",))],
        ),
        (EvidenceState.not_evidenced, _criterion(["Kubernetes"]), []),
        (
            EvidenceState.requires_human_verification,
            _criterion(["distributed systems"], category=CriterionCategory.technical),
            [
                _evidence(
                    "Designed resilient regional services.",
                    field_path="experience.0.summary",
                    match_type="semantic",
                    exact_terms=(),
                )
            ],
        ),
        (
            EvidenceState.requires_human_verification,
            _criterion(["Java"]),
            [_evidence("Not experienced with Java", exact_terms=("Java",), conflicting=True)],
        ),
        (
            EvidenceState.demonstrated,
            _criterion(["Python"], category=CriterionCategory.experience, minimum_years=3),
            [
                _evidence(
                    "Python engineer 2021-2025",
                    field_path="experience.0.summary",
                    exact_terms=("Python",),
                )
            ],
        ),
        (
            EvidenceState.partially_demonstrated,
            _criterion(["Python"], category=CriterionCategory.experience, minimum_years=4),
            [
                _evidence(
                    "Python engineer 2023-2025",
                    field_path="experience.0.summary",
                    exact_terms=("Python",),
                )
            ],
        ),
        (
            EvidenceState.partially_demonstrated,
            _criterion(["Python", "FastAPI"], category=CriterionCategory.technical),
            [
                _evidence(
                    "Python services",
                    field_path="projects.0.summary",
                    exact_terms=("Python",),
                )
            ],
        ),
    ]
    observations: list[LabeledObservation] = []
    for expected, criterion, evidence in cases:
        decision = decide_assessment(criterion, evidence)
        positive = decision.state in {
            EvidenceState.demonstrated,
            EvidenceState.partially_demonstrated,
        }
        observations.append(
            LabeledObservation(
                expected=expected,
                predicted=decision.state,
                positive_claim_supported=bool(evidence) if positive else None,
            )
        )
    return classification_metrics(observations)
