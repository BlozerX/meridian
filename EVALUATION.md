# Evaluation

Artifacts are actual measurements, not targets. `python -m evaluation.run --size dev` creates an isolated SQLite database, seeds it with 123, indexes synthetic documents, executes the cases, measures latency and ingestion, then disposes the database. It never modifies serving data.

| Category | Cases | Ground truth |
|---|---:|---|
| Structured metrics | 20 | Independent SQLAlchemy aggregates |
| Retrieval | 24 | Required document IDs |
| Investigations | 28 | Expected verification status and citation references |
| Unsafe SQL | 10 | Rejection by execution boundary |
| Regional restrictions | 10 | Abstention for forbidden scope |
| Unsupported questions | 8 | Insufficient-evidence response |

The fixed 80/20 development/held-out split is by case index. Cases contain templated variations and vocabulary overlap. This is a reproducible integration benchmark, **not** a rigorous unseen-language test set. SQL cases use predefined SQL; they do not establish text-to-SQL quality. Agent status checks do not establish full answer correctness. Arithmetic and contract calculations have independent unit tests.

## Results

The development run passed **95/100** checks. All five failures were retrieval misses. Dense hash-vector Recall@5 was **0.625**, versus **0.7917** for hybrid fusion. MRR was **0.3257 → 0.5535**, nDCG@5 **0.4009 → 0.6126**, and Precision@5 **0.1250 → 0.1583**. With one relevant document per question, a successful five-result list can have precision 0.2.

Median case latency was **29.05 ms**, P95 **257.90 ms**, and incremental ingestion throughput **659.4 records/s** for 500 events. Replay inserted zero records and recognized all 500 duplicates. These are mixed-case, single-machine SQLite measurements, not production API or PostgreSQL throughput claims. Exact failures and raw measurements: [results.json](evaluation/results/results.json), [results.csv](evaluation/results/results.csv), [REPORT.md](evaluation/results/REPORT.md).

![Retrieval comparison](evaluation/results/retrieval-comparison.png)

The full-profile test generated **1,054,067 sales**, **1,059,950 inventory snapshots**, **211,990 deliveries**, and **28,753 returns** across 240 stores, 1,200 products and 60 suppliers in **30.33 seconds**. This measures bulk generation, not validated per-event ingestion. See [scale.json](evaluation/results/scale.json). The temporary full database is removed after measurement.

## Definitions

- Recall@K: unique relevant retrieved IDs divided by all relevant IDs.
- Precision@K: relevant hits divided by K, here 5.
- MRR: reciprocal rank of first relevant result, zero on a miss, averaged across cases.
- nDCG: discounted binary relevance divided by ideal discounted relevance at K.
- Numeric correctness: relative tolerance `1e-8`, absolute tolerance `0.01`.
- Citation-reference accuracy: findings with nonempty references resolving to the investigation's evidence. This is not entailment accuracy.
- P95: nearest-rank percentile; median uses the ordinary median.
- Forecast MAE/RMSE: fixed-origin chronological 14-day holdout. Both model and naive baseline exclude holdout values from training.

## Failures and unmeasured ablations

Repeated region/month inventory documents are difficult to distinguish with hash vectors. Title-heavy questions favor exact lexical matching, so the hybrid advantage does not prove semantic understanding. Next work should use a paraphrased human-reviewed holdout, realistic distractors, multiple relevant documents and temporal conflicts.

Only dense-versus-hybrid retrieval has been compared under matching conditions. Basic LLM, learned dense retrieval, single-agent versus multi-agent, verification removal, stochastic repeats, human groundedness judgment and provider cost remain **unmeasured**. The optional `verify=False` graph construction is not a validated baseline. No live API credentials were needed for the measured tests.

Verification is an invariant boundary, not a demonstrated statistical improvement in model accuracy. Simpler deterministic workflows may be preferable for fixed questions. More agents add latency and failure paths without necessarily adding information.

`scripts.smoke` exercises real Compose HTTP workflows, persisted vectors and reader privileges. Playwright uses the real API and generates actual screenshots. Publication triggers [GitHub Actions](https://github.com/BlozerX/meridian/actions); consult the run for the exact commit rather than assuming local results guarantee remote success.
