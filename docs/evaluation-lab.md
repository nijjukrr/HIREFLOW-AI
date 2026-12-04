# Evaluation Lab

The Evaluation Lab persists organization-scoped experiments over the existing 20-case `evaluation-gold-v1` synthetic dataset. It reuses the benchmark, retrieval engine, metric definitions, BGE adapter, MiniLM adapter, and fair comparison harness rather than duplicating evaluation behavior.

Experiments record objectives, an immutable dataset version, one or two explicit providers, bounded configuration, runs, metrics, artifacts, latency, model metadata, dataset checksum, failures, and audit events. Owners, admins, and recruiters may create and execute; authenticated organization members may read their tenant's experiments. No candidate records or private candidate data enter Lab reports.

`synthetic` is the deterministic CI fixture. `bge` and `minilm` load explicitly and lazily; loading or inference failures persist a failed run and never fall back silently. Gemini is not supported or enabled. A completed result describes only this small synthetic regression dataset and is not evidence that a model is suitable for hiring decisions.

Migration `0014_evaluation_lab` is reversible. Applying it to an existing PostgreSQL environment requires separate approval.
