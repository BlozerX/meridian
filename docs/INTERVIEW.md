# Interview preparation

## Start with the boundaries

Describe Meridian as a functioning local investigation system over synthetic data. Distinguish implemented adapters from measured model quality. The deterministic planner recognizes a bounded vocabulary; it does not demonstrate general natural-language reasoning. The full enterprise brief is larger than the delivered slice.

## Hybrid retrieval and embeddings

Embeddings map text into numeric vectors so related meaning can be compared geometrically. A learned sentence encoder can place paraphrases nearby even when words differ. The tested default uses hashing of lexical tokens, which is fast, offline and reproducible, but has collisions and cannot establish learned semantic similarity. Normalized vectors have cosine similarity equal to their dot product; otherwise cosine divides the dot product by the product of vector norms.

Retrieval first filters documents by region/department and selects the newest authorized version. It then ranks chunks by vector similarity and by TF-IDF similarity. RRF adds reciprocal ranks with a constant 60, avoiding direct mixing of incomparable score scales. PostgreSQL stores 384-dimensional vectors and a cosine HNSW index; local SQLite computes dot products. The current corpus is small enough to rank all authorized chunks, so no ANN scaling claim is warranted.

Explain why access filtering must happen before ranking: otherwise unauthorized content may affect candidate selection, logs or model context even if final display hides it. Cite immutable chunk and document-version IDs. Reindexing after a model change is necessary; adding model fingerprints is unfinished work.

## State and tool selection

LangGraph nodes update a shared TypedDict containing plan, evidence, citations, analytics and verification results. Conditional edges route unsupported requests directly to abstention, document questions to retrieval and structured tasks to SQL. Simple metric queries can skip retrieval. Verification can trigger one expanded contract lookup, then terminates. A 12-step graph limit, outer timeout and provider retry caps bound work.

The provider produces a Pydantic Plan, not executable Python or privileged SQL. It selects an intent, time range, region and retrieval requirement. Server code validates dates and intersects requested scope with the authenticated principal. SQL templates consume central metric definitions. Fixed tools are less flexible than a general agent but more auditable and cheaper to test.

Snapshots are persisted after nodes for trace inspection. They are not resumable LangGraph checkpoints; interrupted work must restart. Follow-ups verify parent ownership and include prior question context. In-process tasks support cooperative cancellation but need a durable queue for multiple replicas.

## SQL security

Explain all layers: authenticate principal; allowlist role-visible tables; parse exactly one SELECT; reject dangerous functions/schema qualifiers; obtain rows through a server-constructed read-only PostgreSQL connection; apply RLS and application region filters; copy only those rows into an isolated in-memory SQLite snapshot; execute with query-only mode, deadline and output cap. SQL cannot access users, secrets or original database files because they are absent from the snapshot.

PostgreSQL reader role has no write grants, superuser or BYPASSRLS. Scope is transaction-local; an unset value denies records. Trusted code sets `__all__` for authorized broad access. Reader credentials are not end-user credentials: someone possessing them could set a scope, so they remain secret. The API still has a privileged application writer; splitting it further is production work.

## Verification and uncertainty

Gross profit and period changes are reconciled against underlying numbers. Contract credits parse grace/rate/cap/effective dates from matching supplier agreements, then apply deterministic arithmetic to delivery aggregates. Missing/unsupported contracts produce an unverified report. Credits are potential, subject to exclusions; they are never automatically claimed.

Evidence reference checks prove a source exists, not that every source is true. Retrieved documents are untrusted excerpts. Correlation cannot prove causation; the synthetic generator's known mechanism is reserved for evaluation. Lost-sales calculations assume unmet demand would convert at catalog price and ignore substitution, discounting and timing effects.

Forecasting uses chronological training and a fixed-origin holdout to avoid leakage. Compare MAE and RMSE with last-observation persistence. The weekday-mean model may underperform the naive baseline; report that rather than hiding it. Empirical residual bounds are not calibrated confidence intervals. Store/SKU forecasting remains incomplete because sampled aggregate sales cannot reliably establish every store's inventory risk.

## Evaluation and architecture decisions

Recall measures relevant-source coverage, precision measures retrieved relevance, MRR emphasizes the first hit, and nDCG rewards high-ranked hits. The 100-case suite includes numeric queries, retrieval, completed workflows, access attacks and unsupported questions. Its 95 passing cases are deterministic checks, not 95% LLM accuracy. The 24 retrieval questions are title-heavy and templated; use a human-reviewed paraphrase holdout before generalizing the measured hybrid advantage.

The full generator produced 1.054 million sales in 30.33 seconds. Do not confuse bulk insert speed with validated event ingestion, query throughput or distributed scalability. The latter was not measured. Timings are machine-specific and fluctuate with background load.

Multiple specialized stages are useful when tasks need distinct tools, validation and bounded retries. A simple direct SQL tool is better for a fixed metric. More agents add latency and failure modes; only a controlled single-agent comparison can establish benefit. That ablation is unfinished.

## Scaling from millions to billions

Replace full authorized-table copies with partition-pruned warehouse queries and governed semantic views. Use immutable object storage, CDC offsets, idempotent merge keys, lineage and incremental aggregates. Separate document parsing, embedding and investigation workers with a durable queue. Partition indexes by tenant/access boundaries, manage model versions, and benchmark recall/latency under realistic filters. Add workload admission and cost budgets, not just larger machines.

Production needs OIDC/SSO, per-tenant isolation, secret rotation, least-privilege writer roles, encrypted storage/TLS, file-scanning workers, audit retention, recovery tests, observability exporters and an approved cloud cost/network plan. No AWS deployment has happened.

## Source files to study

1. `apps/api/sql.py`: parser boundary, permission-scoped snapshots and read-only reader.
2. `scripts/database_security.py`: reader provisioning and fail-closed RLS.
3. `apps/api/agents.py`: graph, tools, evidence state, verification and reporting.
4. `apps/api/retrieval.py`: versioning, ACLs, vector ranking and fusion.
5. `apps/api/providers.py`: bounded provider interface and deterministic plan parsing.
6. `apps/api/analytics.py`: forecast split, baselines and numerical helpers.
7. `pipelines/generate.py`: reproducible causal data-generating mechanisms.
8. `pipelines/ingest.py`: schema validation, duplicates, constraints and failed records.
9. `apps/api/main.py`: authentication boundary, job lifecycle, SSE and ownership.
10. `evaluation/run.py`: ground truth, metrics, output artifacts and limitations.
11. `tests/test_system.py` and `scripts/smoke.py`: regression and real-service evidence.
12. `apps/web/app/page.tsx` and `apps/web/lib.ts`: real API interaction and stream parsing.
