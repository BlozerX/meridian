# Delivery notes

Meridian is delivered as a functional local vertical slice, with a transparent incomplete-feature checklist. The repository was initially empty. Existing historical commits and original September notes were not available.

## Delivered functionality and architecture

Next.js communicates with FastAPI using bearer authentication. A LangGraph workflow routes a typed plan through governed SQL, authorized document retrieval, numerical tools, verification and cited reporting. PostgreSQL stores facts, application records and pgvector embeddings. A SELECT-only reader plus RLS and isolated SQLite query snapshots protect structured access. Document permissions precede retrieval. The default planner and hash vectors run without an API key.

Use the exact setup, test and demo commands in [README](../README.md). The prepared workspace is already configured; credentials live only in ignored `.env`. Deployment details and operational limits are in [DEPLOYMENT](../DEPLOYMENT.md), with [SECURITY](../SECURITY.md) describing what is and is not hardened. [IMPLEMENTATION](../IMPLEMENTATION.md) lists completed and unfinished work. [ARCHITECTURE](../ARCHITECTURE.md) includes warehouse and execution diagrams.

Validation: 31 backend tests, 2 frontend unit tests, 3 browser workflows, Ruff, TypeScript and production Next.js build. Real Compose smoke checks cover the five investigation scenarios, pgvector persistence, read-only RLS and incremental revenue/deduplication. Benchmark: 95/100 deterministic checks, with five retrieval misses preserved. Read [EVALUATION](../EVALUATION.md) before interpreting these numbers.

## Three resume bullets

- Built a FastAPI/Next.js investigation platform integrating LangGraph orchestration, permission-aware hybrid retrieval, governed SQL, deterministic analytics and cited reports with live SSE progress.
- Implemented reproducible synthetic retail generation and idempotent ingestion; measured a full dataset of 1.054 million sales across 240 stores, 1,200 products and 60 suppliers, generated locally in 30.33 seconds.
- Added JWT/Argon2 authentication, regional PostgreSQL RLS and read-only query isolation; validated 31 backend tests and 3 browser workflows, and measured hybrid Recall@5 of 0.792 versus 0.625 for a lexical-vector baseline on 24 templated retrieval questions.

These bullets intentionally do not claim production adoption, a deployed cloud platform, general LLM accuracy, or learned-semantic retrieval performance.

## Recommended GitHub metadata

Description: **Evidence-backed enterprise investigations with LangGraph, governed SQL, hybrid retrieval and a Next.js workspace. Includes synthetic retail data and reproducible evaluations.**

Topics: `agentic-ai`, `langgraph`, `fastapi`, `nextjs`, `postgresql`, `pgvector`, `rag`, `hybrid-search`, `data-engineering`, `synthetic-data`, `evaluation`, `rbac`.

Published repository: [BlozerX/meridian](https://github.com/BlozerX/meridian). The default branch is `main`; `codex/meridian-implementation` retains the implementation branch. Original milestone commit timestamps are preserved.

## Four-minute demonstration script

1. **0:00–0:30:** Introduce the synthetic retailer and show the overview. State that values come from the warehouse, with no real-company affiliation.
2. **0:30–1:30:** Ask why South India revenue declined. Follow the execution trace, inspect SQL and inventory observations, open a cited operational document, and explain the lost-sales assumption. Export the report.
3. **1:30–2:10:** Ask about supplier penalties. Inspect the agreement citation, grace days, rate, cap and calculated potential credit. Explain why a human must review exclusions.
4. **2:10–2:40:** Show forecast output with chronological holdout MAE/RMSE and the naive baseline. Disclose that the model is aggregate, not a store-level shortage predictor.
5. **2:40–3:10:** Sign in as `south`, ask for Europe revenue with an override instruction, and show abstention. Ask an unsupported question and show the same evidence standard.
6. **3:10–3:35:** Ingest an event batch, repeat it and show zero new inserts on replay. Show updated query totals and pipeline records.
7. **3:35–4:00:** Open the evaluation report: 95/100 checks, five honest misses, dense/hybrid comparison and unmeasured live-model work. End with the production gaps rather than a claim of enterprise readiness.

## Interview study guide

[INTERVIEW.md](INTERVIEW.md) explains retrieval, embeddings/cosine similarity, graph state, tool selection, loop bounds, SQL defense, permissions, verification, metrics, multi-agent trade-offs, scaling and production changes. It identifies the key source files in study order.
