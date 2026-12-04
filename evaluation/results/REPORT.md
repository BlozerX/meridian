# Deterministic evaluation

95/100 checks passed. These are templated integration and retrieval checks, not an estimate of general natural-language accuracy. Seed 123, dev dataset, hash vectors, deterministic planner. The 80/20 split is fixed by case index and is not a rigorous semantic holdout.

Median latency: 29.05 ms; P95: 257.90 ms. Ingestion: 659.4 records/s on this machine. Duplicate replay inserted 0 records.

## Retrieval ablation

```json
{
  "dense": {
    "recall_at_5": 0.625,
    "precision_at_5": 0.125,
    "mrr": 0.32569444444444445,
    "ndcg_at_5": 0.4008704353142783
  },
  "hybrid": {
    "recall_at_5": 0.7916666666666666,
    "precision_at_5": 0.15833333333333335,
    "mrr": 0.5534722222222223,
    "ndcg_at_5": 0.6126083956558563
  }
}
```

## Failures

```json
[
  {
    "id": "M022",
    "category": "retrieval",
    "split": "development",
    "success": false,
    "dense": {
      "recall_at_5": 0.0,
      "precision_at_5": 0.0,
      "mrr": 0,
      "ndcg_at_5": 0.0
    },
    "hybrid": {
      "recall_at_5": 0.0,
      "precision_at_5": 0.0,
      "mrr": 0,
      "ndcg_at_5": 0.0
    },
    "latency_ms": 20.072
  },
  {
    "id": "M025",
    "category": "retrieval",
    "split": "held-out",
    "success": false,
    "dense": {
      "recall_at_5": 0.0,
      "precision_at_5": 0.0,
      "mrr": 0,
      "ndcg_at_5": 0.0
    },
    "hybrid": {
      "recall_at_5": 0.0,
      "precision_at_5": 0.0,
      "mrr": 0,
      "ndcg_at_5": 0.0
    },
    "latency_ms": 22.984
  },
  {
    "id": "M031",
    "category": "retrieval",
    "split": "development",
    "success": false,
    "dense": {
      "recall_at_5": 0.0,
      "precision_at_5": 0.0,
      "mrr": 0,
      "ndcg_at_5": 0.0
    },
    "hybrid": {
      "recall_at_5": 0.0,
      "precision_at_5": 0.0,
      "mrr": 0,
      "ndcg_at_5": 0.0
    },
    "latency_ms": 25.452
  },
  {
    "id": "M033",
    "category": "retrieval",
    "split": "development",
    "success": false,
    "dense": {
      "recall_at_5": 0.0,
      "precision_at_5": 0.0,
      "mrr": 0,
      "ndcg_at_5": 0.0
    },
    "hybrid": {
      "recall_at_5": 0.0,
      "precision_at_5": 0.0,
      "mrr": 0,
      "ndcg_at_5": 0.0
    },
    "latency_ms": 22.258
  },
  {
    "id": "M034",
    "category": "retrieval",
    "split": "development",
    "success": false,
    "dense": {
      "recall_at_5": 0.0,
      "precision_at_5": 0.0,
      "mrr": 0,
      "ndcg_at_5": 0.0
    },
    "hybrid": {
      "recall_at_5": 0.0,
      "precision_at_5": 0.0,
      "mrr": 0,
      "ndcg_at_5": 0.0
    },
    "latency_ms": 28.207
  }
]
```

## Limits

Lexical hash vectors are not learned semantic embeddings. Title-heavy retrieval questions favor keyword matching. Citation checks validate references, not semantic entailment. Live LLM, no-retrieval LLM, single-agent and verification ablations remain unmeasured. SQL cases use predefined queries and do not measure unconstrained text-to-SQL. No production throughput claims are made.
