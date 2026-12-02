import math
import os

import pytest

from backend.app.db.models import CriterionCategory, EvidenceSpan
from backend.app.evaluations.embedding import BGE_MODEL, BGEEmbedding
from backend.app.evaluations.retrieval import EvidenceRetriever


class _SpanSession:
    def __init__(self, spans: list[EvidenceSpan]):
        self.spans = spans

    def scalars(self, _statement: object) -> list[EvidenceSpan]:
        return self.spans


@pytest.mark.live_bge
@pytest.mark.skipif(
    os.getenv("RUN_LIVE_BGE_TEST") != "1",
    reason="set RUN_LIVE_BGE_TEST=1 to download and execute the real BGE model",
)
def test_real_bge_embedding_and_semantic_retrieval():
    provider = BGEEmbedding(model_name=BGE_MODEL, device=os.getenv("EMBEDDING_DEVICE", "cpu"))
    query_vector = provider.embed_query("container orchestration experience")
    document_vector = provider.embed_document(
        "Managed Kubernetes clusters for synthetic retail workloads."
    )

    assert len(query_vector) == len(document_vector) == 384
    assert math.isclose(math.sqrt(sum(value * value for value in query_vector)), 1.0, abs_tol=1e-3)
    assert math.isclose(
        math.sqrt(sum(value * value for value in document_vector)), 1.0, abs_tol=1e-3
    )

    span = EvidenceSpan(
        id="live-bge-span",
        organization_id="synthetic-org",
        resume_version_id="synthetic-resume",
        profile_id="synthetic-profile",
        field_path="experience.0.summary",
        page_number=1,
        snippet="Managed Kubernetes clusters for synthetic retail workloads.",
        start_offset=0,
        end_offset=59,
        uncertainty=0.1,
    )
    retrieved = EvidenceRetriever(provider).retrieve(
        _SpanSession([span]),  # type: ignore[arg-type]
        organization_id="synthetic-org",
        resume_version_id="synthetic-resume",
        category=CriterionCategory.technical,
        description="Container orchestration experience",
        terms=["container orchestration"],
        related_terms=[],
    )

    assert retrieved
    assert retrieved[0].span.id == "live-bge-span"
    assert retrieved[0].match_type == "semantic"
