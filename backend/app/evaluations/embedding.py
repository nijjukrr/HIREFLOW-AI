import hashlib
import math
import re
import threading
from functools import lru_cache
from typing import Protocol

from backend.app.core.config import get_settings

BGE_MODEL = "BAAI/bge-small-en-v1.5"
MINILM_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
EMBEDDING_DIMENSIONS = 384
NORMALIZATION_TOLERANCE = 1e-3

TOKEN_ALIASES = {
    "js": "javascript",
    "reactjs": "react",
    "postgres": "postgresql",
    "py": "python",
    "k8s": "kubernetes",
    "ml": "machinelearning",
    "ai": "artificialintelligence",
    "aws": "amazonwebservices",
    "restful": "restapi",
}


def _validated_text(text: str) -> str:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Embedding input must be a non-empty string")
    return text


def _validated_embedding(vector: object, *, model_id: str) -> list[float]:
    try:
        values = [float(value) for value in vector]  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Embedding model '{model_id}' returned non-numeric output") from exc
    if len(values) != EMBEDDING_DIMENSIONS:
        raise ValueError(
            f"Embedding model '{model_id}' returned {len(values)} dimensions; "
            f"expected {EMBEDDING_DIMENSIONS}"
        )
    if not all(math.isfinite(value) for value in values):
        raise ValueError(f"Embedding model '{model_id}' returned non-finite values")
    magnitude = math.sqrt(sum(value * value for value in values))
    if not math.isclose(magnitude, 1.0, abs_tol=NORMALIZATION_TOLERANCE):
        raise ValueError(
            f"Embedding model '{model_id}' returned a non-normalized vector "
            f"(L2 norm {magnitude:.6f})"
        )
    return values


def normalized_tokens(text: str) -> list[str]:
    raw = re.findall(r"[a-z0-9+#.]+", text.casefold())
    return [TOKEN_ALIASES.get(token.strip("."), token.strip(".")) for token in raw if token]


class EmbeddingProvider(Protocol):
    model_id: str

    def embed(self, text: str) -> list[float]: ...

    def embed_query(self, text: str) -> list[float]: ...

    def embed_document(self, text: str) -> list[float]: ...


class DeterministicHashEmbedding:
    """Offline deterministic provider, available only through explicit configuration."""

    model_id = "deterministic-token-hash-embedding-v1"
    dimensions = EMBEDDING_DIMENSIONS

    def embed_document(self, text: str) -> list[float]:
        text = _validated_text(text)
        vector = [0.0] * self.dimensions
        tokens = normalized_tokens(text)
        features = tokens + [
            f"{left}_{right}" for left, right in zip(tokens, tokens[1:], strict=False)
        ]
        for feature in features:
            digest = hashlib.blake2b(feature.encode(), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimensions
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign
        magnitude = math.sqrt(sum(value * value for value in vector))
        if not magnitude:
            raise ValueError("Embedding input must contain at least one searchable token")
        return [float(value / magnitude) for value in vector]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_document(text)

    def embed(self, text: str) -> list[float]:
        """Backward-compatible alias for document embedding."""
        return self.embed_document(text)


class SentenceTransformerEmbedding:
    """Lazy MiniLM-compatible semantic provider; ``embed`` means document embedding."""

    dimensions = EMBEDDING_DIMENSIONS

    def __init__(self, model_name: str = MINILM_MODEL, device: str = "cpu"):
        self.model_id = model_name
        self.device = device
        self._model: object | None = None
        self._model_lock = threading.Lock()
        self._inference_lock = threading.Lock()

    def _load_model(self) -> object:
        if self._model is not None:
            return self._model
        with self._model_lock:
            if self._model is not None:
                return self._model
            try:
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(self.model_id, device=self.device)
            except Exception as exc:
                raise RuntimeError(
                    f"Unable to load embedding model '{self.model_id}' on device "
                    f"'{self.device}'. Install semantic dependencies with "
                    '`pip install -e ".[semantic]"` and ensure the model is available '
                    "from Hugging Face or the local model cache."
                ) from exc
        return self._model

    def _encode(self, text: str) -> list[float]:
        text = _validated_text(text)
        model = self._load_model()
        try:
            with self._inference_lock:
                vector = model.encode(  # type: ignore[attr-defined]
                    text, normalize_embeddings=True
                )
        except Exception as exc:
            raise RuntimeError(
                f"Embedding model '{self.model_id}' failed during inference"
            ) from exc
        return _validated_embedding(vector, model_id=self.model_id)

    def embed_query(self, text: str) -> list[float]:
        return self._encode(text)

    def embed_document(self, text: str) -> list[float]:
        return self._encode(text)

    def embed(self, text: str) -> list[float]:
        """Backward-compatible alias for document embedding."""
        return self.embed_document(text)


class BGEEmbedding(SentenceTransformerEmbedding):
    """Lazy BGE-small provider with asymmetric query/document encoding."""

    def __init__(self, model_name: str = BGE_MODEL, device: str = "cpu"):
        super().__init__(model_name=model_name, device=device)

    def embed_query(self, text: str) -> list[float]:
        return self._encode(f"{BGE_QUERY_PREFIX}{_validated_text(text)}")


@lru_cache(maxsize=8)
def _provider_for_configuration(
    provider_name: str, model_name: str, device: str
) -> EmbeddingProvider:
    if provider_name == "bge":
        return BGEEmbedding(model_name=model_name, device=device)
    if provider_name == "minilm":
        return SentenceTransformerEmbedding(model_name=model_name, device=device)
    if provider_name == "hash":
        return DeterministicHashEmbedding()
    raise ValueError(
        f"Unsupported embedding provider '{provider_name}'. Choose one of: bge, minilm, hash"
    )


def default_embedding_provider(
    provider_name: str | None = None,
    model_name: str | None = None,
    device: str | None = None,
) -> EmbeddingProvider:
    """Return one cached, lazily loaded provider for the resolved configuration."""
    settings = get_settings()
    resolved_provider = provider_name or settings.embedding_provider
    resolved_model = model_name or settings.embedding_model
    resolved_device = device or settings.embedding_device
    if resolved_provider == "minilm" and resolved_model == BGE_MODEL:
        resolved_model = MINILM_MODEL
    return _provider_for_configuration(resolved_provider, resolved_model, resolved_device)


def cosine_similarity(left: list[float], right: list[float]) -> float:
    return max(0.0, min(1.0, sum(a * b for a, b in zip(left, right, strict=False))))
