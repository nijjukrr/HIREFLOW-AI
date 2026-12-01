import hashlib
import importlib.util
import math
import re
from typing import Protocol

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


def normalized_tokens(text: str) -> list[str]:
    raw = re.findall(r"[a-z0-9+#.]+", text.casefold())
    return [TOKEN_ALIASES.get(token.strip("."), token.strip(".")) for token in raw if token]


class EmbeddingProvider(Protocol):
    model_id: str

    def embed(self, text: str) -> list[float]: ...


class DeterministicHashEmbedding:
    """Offline, versioned retrieval embedding; not proof of candidate capability."""

    model_id = "deterministic-token-hash-embedding-v1"
    dimensions = 384

    def embed(self, text: str) -> list[float]:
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
        return [value / magnitude for value in vector] if magnitude else vector


class SentenceTransformerEmbedding:
    """Production semantic embedding adapter loaded only when the optional extra is installed."""

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        if importlib.util.find_spec("sentence_transformers") is None:
            raise RuntimeError(
                "Semantic embeddings require the optional 'semantic' dependency group"
            )
        from sentence_transformers import SentenceTransformer

        self.model_id = model_name
        self._model = SentenceTransformer(model_name)

    def embed(self, text: str) -> list[float]:
        vector = self._model.encode(text, normalize_embeddings=True)
        return [float(value) for value in vector]


def default_embedding_provider() -> EmbeddingProvider:
    """Prefer the real semantic adapter and retain a reproducible offline fallback."""
    if importlib.util.find_spec("sentence_transformers") is not None:
        return SentenceTransformerEmbedding()
    return DeterministicHashEmbedding()


def cosine_similarity(left: list[float], right: list[float]) -> float:
    return max(0.0, min(1.0, sum(a * b for a, b in zip(left, right, strict=False))))
