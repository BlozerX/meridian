# Architecture and trade-offs

## Design boundary

The delivered system is a local, single-process investigation service with a separate Next.js frontend and PostgreSQL deployment. It deliberately keeps computation in typed Python tools and allows a model to propose only a validated plan. It is not a general code-execution agent. The API never imports the evaluation ground-truth manifest; serving images do not copy evaluation code or generated ground truth. Database and document evidence are the only sources used by investigations.

## Warehouse

```mermaid
erDiagram
    dim_region ||--o{ dim_store : contains
    dim_region ||--o{ fact_sales : scopes
    dim_store ||--o{ fact_sales : records
    dim_product ||--o{ fact_sales : sold
    dim_supplier ||--o{ dim_product : supplies
    dim_supplier ||--o{ fact_deliveries : delivers
    dim_store ||--o{ fact_inventory : snapshots
    dim_product ||--o{ fact_inventory : stocks
    fact_sales ||--o{ fact_returns : returned
```

Sales records represent single-product orders; inventory is sampled store/product/day availability. Dates are ISO date strings for SQLite/PostgreSQL portability, and category is denormalized into product. Region is carried on facts so permission filters are direct and indexed. Ingestion verifies that store and fact region match, that products exist, and that returns match the originating sale. The model lacks some domains from the original brief; no unsupported metric is synthesized to fill that gap.

Full generation uses seeded seasonal demand, promotional uplift, an availability constraint, delivery delays and a September Audio defect incident. Sales equal fulfilled demand multiplied by price; shortages therefore reduce sales through the generating mechanism. These known mechanisms are not proof of causality in the production reporting pipeline.

## Query execution

SQLGlot requires one SELECT, allowlisted tables and functions, no schema qualifiers, no CTEs and no destructive operations. A server-constructed SQLAlchemy SELECT copies only authorized rows to a fresh in-memory SQLite database. The untrusted query executes there with query-only mode, no loaded extensions, a three-second execution interrupt and a 500-row response cap. PostgreSQL deployments additionally use a SELECT-only, non-superuser, non-BYPASSRLS reader with transaction-local region scope and a five-second server statement timeout. An unset region denies rows; `__all__` is set by trusted code for enterprise principals. Caller-supplied SQL never reaches PostgreSQL.

This extra boundary is simple to test and prevents queries from touching application tables or host files. It is not a scalable analytical engine: copying large authorized tables costs time and memory before execution. For a production warehouse, replace it with governed semantic views, vetted queries, real query budgets and database-native RLS, using a read-only connection for the entire query. DuckDB was not introduced because the slice does not yet have a workload requiring a second persistent analytical engine.

## Retrieval

PDF text extraction or UTF-8 parsing precedes normalization. Documents carry scope, department, digest and version. Chunking uses 180-word windows with 40-word overlap. Only authorized latest versions participate in candidate generation. Sentence Transformers can supply normalized 384-dimensional learned embeddings; the tested default is a 384-dimensional normalized hash vector and does not demonstrate learned semantics.

Compose persists embeddings in pgvector and computes cosine distance there; SQLite uses NumPy dot products of normalized vectors. TF-IDF provides a lexical channel. Reciprocal rank fusion adds `1/(60 + rank)` for positive-scoring candidates from each channel. Ranks are fused, rather than directly adding incompatible cosine and lexical scores. Source IDs map every excerpt back to a permitted document version. HNSW exists, but this small implementation loads all authorized chunks and does not benchmark approximate-nearest-neighbor scalability. Cross-encoder reranking and PostgreSQL full-text ranking remain future work.

Changing embedding models requires an explicit rebuild of the index with matching dimensions; mixed-model indexes are not supported. PDF uploads are text-only, not OCR, and have size/page limits. Source text is never used to choose privileged tools or alter a principal. Reports render excerpts as untrusted source content.

## Investigation graph

```mermaid
flowchart TD
    P[Planning] -->|unsupported or unauthorized| R[Reporting]
    P -->|structured task| S[SQL]
    P -->|document-only| D[Retrieval]
    S -->|needs documents| D
    S -->|simple metric| A[Analytics]
    D --> A
    A --> V[Verification]
    V -->|missing supplier agreement; once only| RP[Replan retrieval]
    RP --> D
    V --> R
```

Typed state contains plan, principal, evidence, citations, computed analysis and verification issues. Independent capabilities have distinct responsibilities, but the current graph executes nodes sequentially. The default planner routes a bounded vocabulary; the OpenAI-compatible/Ollama adapter requests JSON conforming to the same Pydantic schema. It cannot issue arbitrary Python, grant permissions or execute business mutations.

The graph has a 12-step budget and 90-second outer timeout. HTTP provider calls have 20-second timeouts, three bounded attempts with exponential backoff, and a 500-output-token cap. This is not a full monetary budget system: real usage is recorded when returned; unknown cost remains null. Durable state snapshots and events are stored after nodes. Restarts mark in-flight work interrupted; they do not resume partially completed graphs. Cancellation is cooperative at node boundaries; an already-running synchronous tool may finish in its worker thread.

Numerical verification checks finite values, gross-profit reconciliation, period-change reconciliation, evidence truncation and contract coverage. It does not prove semantic entailment for arbitrary uploaded documents. Contract extraction supports the seeded agreement grammar and validity interval. Unsupported wording causes abstention rather than a guessed credit rate. Potential credits still depend on unassessed exclusions.

## Analytics

Period changes, gross profit, stockout shares, lost-sales estimates and unit returns originate in SQL or Python arithmetic. Forecasting uses weekday means from the last eight matching observations, a fixed-origin 14-day holdout, and a last-observation naive baseline. Prediction intervals use holdout absolute residuals; they are not coverage-calibrated. Sales are a censored proxy for demand and zero-filling sampled gaps is an explicit assumption. Robust-MAD anomaly and Pearson association helpers exist; the correlation helper is not currently routed by the product.

## Scaling path

Move jobs to durable workers and a queue before adding API replicas. Store content in encrypted object storage, keep immutable document versions and model fingerprints, and index tenant/department partitions. Replace table copies with partition-pruned warehouse queries and enforce both tenant and row policies at the data layer. For billions of facts use partitioned columnar storage, incremental rollups, CDC, workload management and explicit lineage. Benchmark query latency, memory and retrieval quality on representative workloads before selecting distributed tools.

FastAPI provides typed contracts, SQLAlchemy portability, Alembic schema evolution, LangGraph explicit control flow, and Next.js a testable product surface. Redis, Terraform and extra agent frameworks were not added merely to increase technology count. AWS is an architectural proposal, not a deployment claim.

Implementation references: [LangGraph StateGraph](https://reference.langchain.com/python/langgraph/graph/state/StateGraph) and [PostgreSQL row security](https://www.postgresql.org/docs/17/ddl-rowsecurity.html).
