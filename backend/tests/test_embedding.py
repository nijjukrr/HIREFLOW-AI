import math
import sys
from types import ModuleType

import pytest
from pydantic import ValidationError

from backend.app.core.config import Settings
from backend.app.db.models import CriterionCategory, EvidenceSpan
from backend.app.evaluations.embedding import (
    BGE_MODEL,
    BGE_QUERY_PREFIX,
    MINILM_MODEL,
    BGEEmbedding,
    DeterministicHashEmbedding,
    SentenceTransformerEmbedding,
    _provider_for_configuration,
    default_embedding_provider,
)
from backend.app.evaluations.retrieval import EvidenceRetriever


def unit_vector() -> list[float]:
    return [1.0, *([0.0] * 383)]


def install_fake_sentence_transformer(monkeypatch, *, output=None, load_error=None):
    module = ModuleType("sentence_transformers")
    instances = []

    class FakeSentenceTransformer:
        def __init__(self, model_name, device):
            if load_error:
                raise load_error
            self.model_name = model_name
            self.device = device
            self.calls = []
            instances.append(self)

        def encode(self, text, *, normalize_embeddings):
            self.calls.append((text, normalize_embeddings))
            return unit_vector() if output is None else output

    module.SentenceTransformer = FakeSentenceTransformer
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)
    return instances


def test_bge_loads_lazily_on_cpu_and_reuses_one_model(monkeypatch):
    instances = install_fake_sentence_transformer(monkeypatch)
    provider = BGEEmbedding()
    assert provider.model_id == BGE_MODEL
    assert provider.device == "cpu"
    assert provider._model is None
    assert instances == []

    first = provider.embed_document("Python services")
    second = provider.embed_document("API systems")

    assert len(instances) == 1
    assert instances[0].model_name == BGE_MODEL
    assert instances[0].device == "cpu"
    assert first == second == unit_vector()
    assert all(isinstance(value, float) for value in first)


def test_bge_applies_query_prefix_only_to_queries(monkeypatch):
    instances = install_fake_sentence_transformer(monkeypatch)
    provider = BGEEmbedding(device="cpu")

    provider.embed_query("Python engineering")
    provider.embed_document("Python resume evidence")
    provider.embed("Legacy document call")

    assert instances[0].calls == [
        (f"{BGE_QUERY_PREFIX}Python engineering", True),
        ("Python resume evidence", True),
        ("Legacy document call", True),
    ]


@pytest.mark.parametrize(
    ("output", "message"),
    [
        ([1.0, 0.0], "2 dimensions"),
        ([math.nan, *([0.0] * 383)], "non-finite"),
        ([2.0, *([0.0] * 383)], "non-normalized"),
        (["not-a-number", *([0.0] * 383)], "non-numeric"),
    ],
)
def test_bge_rejects_invalid_model_output(monkeypatch, output, message):
    install_fake_sentence_transformer(monkeypatch, output=output)
    with pytest.raises(ValueError, match=message):
        BGEEmbedding().embed_document("valid input")


def test_embedding_input_must_be_non_empty(monkeypatch):
    install_fake_sentence_transformer(monkeypatch)
    with pytest.raises(ValueError, match="non-empty string"):
        BGEEmbedding().embed_query("  ")
    with pytest.raises(ValueError, match="non-empty string"):
        DeterministicHashEmbedding().embed_document("")


def test_model_loading_failure_is_actionable(monkeypatch):
    install_fake_sentence_transformer(monkeypatch, load_error=OSError("offline"))
    with pytest.raises(RuntimeError) as error:
        BGEEmbedding(model_name=BGE_MODEL).embed_document("resume evidence")
    message = str(error.value)
    assert BGE_MODEL in message
    assert 'pip install -e ".[semantic]"' in message
    assert "Hugging Face" in message


def test_provider_selection_and_cached_instances():
    _provider_for_configuration.cache_clear()
    bge = default_embedding_provider("bge", BGE_MODEL, "cpu")
    minilm = default_embedding_provider("minilm", MINILM_MODEL, "cpu")
    hashed = default_embedding_provider("hash", "ignored", "cpu")

    assert isinstance(bge, BGEEmbedding)
    assert isinstance(minilm, SentenceTransformerEmbedding)
    assert not isinstance(minilm, BGEEmbedding)
    assert isinstance(hashed, DeterministicHashEmbedding)
    assert default_embedding_provider("bge", BGE_MODEL, "cpu") is bge
    assert default_embedding_provider("minilm").model_id == MINILM_MODEL
    assert bge._model is None
    assert minilm._model is None
    with pytest.raises(ValueError, match="Unsupported embedding provider"):
        default_embedding_provider("unknown", BGE_MODEL, "cpu")


def test_embedding_configuration_validation(monkeypatch):
    monkeypatch.delenv("EMBEDDING_PROVIDER", raising=False)
    assert Settings().embedding_provider == "bge"
    with pytest.raises(ValidationError):
        Settings(embedding_provider="unknown")
    with pytest.raises(ValidationError, match="cannot be empty"):
        Settings(embedding_model=" ")


def test_minilm_query_document_and_legacy_calls_remain_compatible(monkeypatch):
    instances = install_fake_sentence_transformer(monkeypatch)
    provider = SentenceTransformerEmbedding()
    provider.embed_query("query")
    provider.embed_document("document")
    provider.embed("legacy document")
    assert instances[0].calls == [
        ("query", True),
        ("document", True),
        ("legacy document", True),
    ]


def test_hash_provider_is_deterministic_normalized_and_compatible():
    provider = DeterministicHashEmbedding()
    first = provider.embed("Python FastAPI")
    assert first == provider.embed_query("Python FastAPI")
    assert first == provider.embed_document("Python FastAPI")
    assert len(first) == 384
    assert math.isclose(math.sqrt(sum(value * value for value in first)), 1.0)


class RecordingEmbedding:
    model_id = "recording-test-provider"

    def __init__(self):
        self.queries = []
        self.documents = []

    def embed_query(self, text):
        self.queries.append(text)
        return unit_vector()

    def embed_document(self, text):
        self.documents.append(text)
        return unit_vector()

    def embed(self, text):
        raise AssertionError("Retrieval must use explicit query/document methods")


def test_retrieval_uses_asymmetric_methods_and_preserves_rules(db):
    spans = [
        ("skills.0", "Python", 0.1),
        ("skills.1", "SQL", 0.1),
        ("skills.2", "Built resilient regional services", 0.1),
        ("skills.3", "No Python experience", 0.2),
        ("experience.0.summary", "Led a large team", 0.1),
    ]
    for index, (field_path, snippet, uncertainty) in enumerate(spans):
        db.add(
            EvidenceSpan(
                organization_id="org",
                resume_version_id="resume",
                profile_id="profile",
                field_path=field_path,
                page_number=1,
                snippet=snippet,
                start_offset=index * 40,
                end_offset=index * 40 + len(snippet),
                uncertainty=uncertainty,
            )
        )
    db.commit()
    embeddings = RecordingEmbedding()
    results = EvidenceRetriever(embeddings).retrieve(
        db,
        organization_id="org",
        resume_version_id="resume",
        category=CriterionCategory.skill,
        description="Production Python engineering",
        terms=["Python"],
        related_terms=["SQL"],
    )

    assert embeddings.queries == ["Production Python engineering Python SQL"]
    assert embeddings.documents == [snippet for _, snippet, _ in spans]
    assert [item.match_type for item in results] == ["exact", "exact", "related", "semantic"]
    assert any(item.conflicting for item in results if item.match_type == "exact")
    assert all(item.span.field_path != "experience.0.summary" for item in results)
