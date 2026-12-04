import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

directory = Path("evaluation/results")
summary = json.loads((directory / "results.json").read_text())["summary"]
metrics = ["recall_at_5", "mrr", "ndcg_at_5"]
x = np.arange(len(metrics))
fig, ax = plt.subplots(figsize=(8, 4.5), layout="constrained")
for offset, mode, color in [(-0.18, "dense", "#a7b7ac"), (0.18, "hybrid", "#2c6650")]:
    bars = ax.bar(
        x + offset,
        [summary["retrieval"][mode][m] for m in metrics],
        width=0.36,
        label=mode.title(),
        color=color,
    )
    ax.bar_label(bars, fmt="%.3f", padding=3, fontsize=10)
ax.set_xticks(x, ["Recall@5", "MRR", "nDCG@5"])
ax.set_ylim(0, 1.12)
ax.set_ylabel("Score")
ax.set_title("Meridian: offline retrieval comparison", loc="left", fontsize=15, pad=20)
ax.spines[["top", "right"]].set_visible(False)
ax.legend(frameon=False, loc="upper right")
fig.supxlabel("24 templated questions · Hash vectors · Synthetic development dataset", fontsize=9)
fig.savefig(directory / "retrieval-comparison.png", dpi=180)
fig.savefig(directory / "retrieval-comparison.svg")
