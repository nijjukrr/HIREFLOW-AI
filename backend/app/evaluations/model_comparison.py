import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from backend.app.evaluations.benchmark import BENCHMARK_VERSION, run_benchmark
from backend.app.evaluations.embedding import EmbeddingProvider, default_embedding_provider

COMPARISON_VERSION = "embedding-comparison-v1"


def run_model_comparison(
    providers: dict[str, EmbeddingProvider], *, executed_at: datetime | None = None
) -> dict[str, Any]:
    """Measure explicit providers on identical inputs without selecting a hiring model."""
    if len(providers) < 2:
        raise ValueError("At least two explicitly configured providers are required")
    timestamp = executed_at or datetime.now(UTC)
    return {
        "comparison_version": COMPARISON_VERSION,
        "dataset_version": BENCHMARK_VERSION,
        "executed_at": timestamp.isoformat(),
        "configuration": {
            "semantic_similarity_threshold": 0.18,
            "embedding_dimensions": 384,
            "normalized_embeddings_required": True,
            "query_document_encoding": "provider-specific",
        },
        "results": {
            name: run_benchmark(provider) for name, provider in providers.items()
        },
        "interpretation": (
            "Metrics describe this synthetic benchmark only. They do not establish real-world "
            "hiring accuracy or authorize automated candidate decisions."
        ),
    }


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compare real embedding providers on HireFlow's versioned synthetic benchmark."
    )
    parser.add_argument(
        "--providers",
        nargs="+",
        choices=("bge", "minilm"),
        default=("bge", "minilm"),
        help="Providers to load explicitly; model-loading failures abort the experiment.",
    )
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--output", type=Path, help="Optional JSON result path.")
    return parser.parse_args()


def main() -> None:
    args = _arguments()
    providers = {
        name: default_embedding_provider(provider_name=name, device=args.device)
        for name in dict.fromkeys(args.providers)
    }
    report = run_model_comparison(providers)
    serialized = json.dumps(report, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(f"{serialized}\n", encoding="utf-8")
    print(serialized)


if __name__ == "__main__":
    main()
