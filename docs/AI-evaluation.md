# AI evaluation strategy

M3 includes a 20-case, versioned synthetic regression benchmark that exercises retrieval and the decision engine. On 2 December 2026 it measured 0.8421 retrieval precision, 1.0 retrieval recall, 0.9143 retrieval F1, 1.0 state accuracy and macro F1, 1.0 human-verification recall, and 0 unsupported-claim rate. See [the benchmark report](evaluation-benchmark.md). These are deterministic developer-regression results, not estimates of real-world hiring accuracy. Production quality remains **not measured** until a locked, licensed, independently reviewed dataset is run.

Two local browser-E2E evaluations using SQLite and the offline fallback measured 11.698–14.642 ms engine latency (13.170 ms mean). This excludes resume processing and network/UI time and is not a production benchmark.

## M3 evaluation contract

- Deterministic exact and recruiter-configured related-term rules are authoritative.
- The versioned BGE-small adapter retrieves potentially relevant spans using asymmetric query/document encoding; MiniLM remains selectable and an explicitly configured token-hash provider supports offline CI. Similarity alone always becomes `requires_human_verification`, and a configured semantic provider never degrades silently to another provider.
- Positive claims must cite an immutable resume-version snapshot with page, character offsets, and snippet.
- `not_evidenced` is unscored. The total score is calculated only over evidenced criteria, while evidence coverage exposes how much configured weight was scored.
- Conflicting or duration-ambiguous evidence is unscored and routed to a recruiter.
- Re-running the same job, criteria checksum, resume version, and engine version returns the same stored result.
- Recruiter corrections append audit records and never overwrite the original engine state.

## Dataset design

Use synthetic resumes and answers plus an appropriately licensed, consented evaluation set. Split development and locked test sets. Human reference labels require two trained reviewers, documented adjudication, explicit ambiguity, and per-criterion evidence spans. Store dataset/version/license and never mix real applicant data into benchmarks by default.

## Metrics

- **Extraction:** field precision/recall/F1, exact/normalized match, source-span correctness, schema failure rate.
- **Evidence:** state macro-F1, evidence-support rate, citation precision/recall, unsupported-claim rate, human-verification recall, calibration by uncertainty bucket.
- **Matching:** nDCG or pairwise agreement only against human-reviewed relevance labels; never translate relevance into a hiring decision.
- **Interview:** approved-scope adherence, follow-up relevance, transcript word error rate on consented/synthetic audio, rubric evidence support, interruption recovery.
- **Operations:** end-to-end and provider latency percentiles, retry/failure rate, tokens/audio duration, estimated/actual cost, cache hit rate.

## Run contract

Each run freezes dataset, code commit, prompt, schema, provider/model, embedding/retrieval, criteria, taxonomy, parameters, and random seed where supported. Results include numerator/denominator, confidence interval where appropriate, slice breakdowns, raw error samples, and known limitations. A failed or partial run is visibly labeled and cannot replace a baseline.

## Release gates

Initial numeric thresholds are not invented. The first locked baseline establishes distributions; product owners then approve thresholds based on risk and error review. Non-negotiable gates are zero schema-invalid persisted outputs, zero autonomous rejections, evidence attached to every positive claim, and safe conversion of unresolved ambiguity to human verification.

## Continuous evaluation

Run compact regression cases in CI and the complete locked suite before a provider/model/prompt/retrieval change. Production monitoring tracks drift signals and human correction patterns without treating recruiter behavior as unquestioned ground truth.

