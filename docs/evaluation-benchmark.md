# Evaluation benchmark

## Dataset

`evaluation-gold-v1` is a versioned set of 20 entirely synthetic cases stored in
`backend/app/evaluations/data/evaluation_gold_v1.json`. Each case defines a criterion, synthetic
resume evidence spans with page and field provenance, expected retrieved span IDs and match types,
and an expected four-state evaluation outcome.

The set covers exact and related-term matches, deterministic semantic fixtures, missing evidence,
negated and conflicting claims, duration thresholds, incomplete multi-term evidence, prompt-like
resume text, and insufficient context. No real candidate information is included.

Run it with:

```bash
python -m backend.app.evaluations.benchmark
```

## Metrics

- **Retrieval precision:** expected retrieved spans divided by all retrieved spans.
- **Retrieval recall:** expected retrieved spans found divided by all expected spans.
- **Retrieval F1:** harmonic mean of retrieval precision and recall.
- **State accuracy:** exact agreement across the four evidence states.
- **Macro precision/recall/F1:** unweighted average of per-state classification metrics.
- **Human-verification recall:** expected human-verification cases routed to that state.
- **Evidence-support rate:** positive decisions backed by an expected retrieved citation.
- **Reproducibility rate:** cases producing the same ordered span IDs and match types twice.

## Results — 2 December 2026

| Measurement | Result |
| --- | ---: |
| Cases | 20 |
| Overall retrieval precision | 0.8421 |
| Overall retrieval recall | 1.0000 |
| Overall retrieval F1 | 0.9143 |
| Exact retrieval F1 | 1.0000 |
| Related-term retrieval F1 | 1.0000 |
| Semantic-fixture retrieval F1 | 1.0000 |
| Evaluation state accuracy | 1.0000 |
| Evaluation macro F1 | 1.0000 |
| Human-verification recall | 1.0000 |
| Evidence-support rate | 1.0000 |
| Unsupported-claim rate | 0.0000 |
| Reproducibility rate | 1.0000 |

The three overall false positives are contextual spans returned for experience, education, or
project criteria. They do not create positive findings; the decision engine returns
`not_evidenced`. The result is retained because it quantifies the current broad context behavior.

## Live BGE smoke test

The normal suite skips model downloads. To run a real CPU smoke test with no provider fallback:

```powershell
$env:RUN_LIVE_BGE_TEST="1"
python -m pytest -q -m live_bge backend/tests/test_live_bge.py
```

This loads `BAAI/bge-small-en-v1.5`, verifies normalized 384-dimensional query/document vectors,
and performs semantic retrieval. It requires semantic dependencies, network access or a populated
Hugging Face cache, and sufficient memory.

On 2 December 2026 this smoke test passed on CPU inside the semantic Docker image using the real
model and the persistent Compose Hugging Face cache. No fallback provider was involved.

## BGE and MiniLM comparison

The comparison runner evaluates both real providers on the same versioned cases and records the
dataset, model identifiers, execution timestamp, retrieval metrics, state metrics and relevant
configuration. It aborts on model-loading failure and never substitutes deterministic embeddings.

Run it in an environment with the `semantic` dependencies and model cache/network access:

```powershell
python -m backend.app.evaluations.model_comparison --providers bge minilm --device cpu --output artifacts/embedding-comparison.json
```

On 4 December 2026 the host attempt was **not executed successfully** because
`sentence-transformers` was not installed. No BGE-versus-MiniLM result or superiority claim was
recorded. Deterministic tests validate only comparison plumbing and report structure.

## Limitations

This is a small developer regression benchmark, not evidence of real-world hiring accuracy. Its
semantic fixture uses a deterministic synthetic concept encoder so normal CI measures retrieval
plumbing and decision safeguards without representing BGE quality. Labels were authored for tests,
not independently double-reviewed. The set does not represent multilingual resumes, OCR noise,
complex tables, every occupation, demographic performance, calibration, or production prevalence.
A locked, licensed, consented, independently labeled set remains required for production claims.
