# Implementation status

Verified 5 December 2026. This is a working vertical slice; the full enterprise specification is **not complete**.

## Implemented and tested

- [x] Related sales, inventory, delivery and return facts; product, store, region and supplier dimensions; migrations and indexes.
- [x] Two-year incidents and test/dev/full profiles. Full run: 1,054,067 sales, 240 stores, 1,200 products, 60 suppliers.
- [x] Idempotent ingestion, conflicting-ID rejection, cumulative return validation, failed-record summaries and run history; four event types.
- [x] Central metrics, protected SQL, row caps and execution deadlines.
- [x] Argon2/JWT, regional/department permissions, admin boundaries, ownership checks and audit records.
- [x] PDF/Markdown/text parsing, versioned chunks, hash embeddings, pgvector persistence/cosine queries and TF-IDF/RRF retrieval.
- [x] Typed LangGraph state, conditional routing, bounded replan, scoped follow-ups, persisted traces and reports.
- [x] Revenue/profit/returns/inventory/lost-sales computations, agreement-derived credit estimates and aggregate forecasts with naive comparison.
- [x] Numerical checks, abstention, bounded execution and cancellation.
- [x] Next.js overview, investigation workspace, data explorer, knowledge base, pipelines, observability, SSE, source previews and JSON export.
- [x] 31 backend tests, 2 frontend unit tests, 3 real-browser workflows, lint/type checks and production build.
- [x] 100-case evaluation, JSON/CSV/failure report, measured retrieval chart and million-sale scale measurement.
- [x] Real Compose startup and PostgreSQL/pgvector HTTP integration checks.
- [x] SELECT-only PostgreSQL reader and regional RLS, checked through the live smoke script.
- [x] Setup, architecture, security, evaluation, history and interview documentation; actual screenshots and milestone commits.

## Adapters or definitions not fully evaluated

- [ ] OpenAI-compatible/Ollama planning: implemented adapter, no live evaluation or calibrated pricing.
- [ ] Sentence Transformers: optional adapter, no downloaded weights or learned-vector benchmark.
- [ ] Correlation: helper exists, not routed in the product or extensively validated.
- [x] Repository published at https://github.com/BlozerX/meridian with milestone history and GitHub Actions enabled. Remote run status is available on the Actions page.

## Still incomplete from the original brief

- [ ] Customer, date, warehouse, purchase-order, campaign, support and accounting domains and their dependent analytics.
- [ ] Hundreds of substantive documents; dev seed currently has 67 templated documents.
- [ ] Store/SKU shortage forecasting; delivered forecast is aggregate observed sales.
- [ ] General natural-language SQL, ambiguity clarification and general semantic entailment verification.
- [ ] Cross-encoder reranking, model fingerprints/reindex tooling and PostgreSQL full-text retrieval.
- [ ] CDC, persisted source offsets, ingestion retries, distributed ingestion and object storage.
- [ ] Parallel agent fan-out, resumable checkpoints, durable workers, shared cancellation and monetary budgets.
- [ ] Validated single-agent/no-RAG/no-verification baselines and six-way LLM ablations.
- [ ] SSO/MFA, key rotation, complete least-privilege deployment, distributed rate limits, isolated parsing and security review.
- [ ] OpenTelemetry export, real inference costs, freshness alerts and operational SLOs.
- [ ] AWS/Terraform deployment and enterprise-scale load/restore/failover tests.

Mandatory revenue, supplier estimates, restricted-access, missing-evidence and incremental-event scenarios work. Forecasting is partial relative to the requested store-level scenario. Missing features are not filled with fabricated dashboard values.
