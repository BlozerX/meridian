from datetime import date, timedelta

import numpy as np
from scipy import stats


def compare_periods(rows: list[dict]) -> dict:
    if len(rows) < 2:
        return {"available": False, "reason": "Two periods are required"}
    previous, current = rows[-2], rows[-1]
    before, after = float(previous["revenue"]), float(current["revenue"])
    return {
        "available": True,
        "previous_period": previous["period"],
        "current_period": current["period"],
        "change": round(after - before, 2),
        "change_pct": round(100 * (after - before) / before, 2) if before else None,
    }


def forecast(rows: list[dict], horizon=14) -> dict:
    if len(rows) < 56:
        return {"available": False, "reason": "At least 56 observed days are required"}
    lookup = {row["date"]: float(row["units"]) for row in rows}
    first, last = date.fromisoformat(min(lookup)), date.fromisoformat(max(lookup))
    values = np.array(
        [lookup.get((first + timedelta(days=i)).isoformat(), 0) for i in range((last - first).days + 1)]
    )
    # Fixed-origin chronological holdout, with no holdout values in either model.
    train, test = values[:-14], values[-14:]

    def seasonal_model(series, n):
        return np.array(
            [np.mean(series[np.arange(len(series)) % 7 == (len(series) + i) % 7][-8:]) for i in range(n)]
        )

    prediction = seasonal_model(train, len(test))
    naive = np.repeat(train[-1], len(test))
    residuals = test - prediction
    radius = float(np.quantile(np.abs(residuals), 0.9))
    future = seasonal_model(values, horizon)
    return {
        "available": True,
        "model": "weekday mean over last 8 observations",
        "holdout_days": 14,
        "train_days": len(train),
        "mae": round(float(np.mean(np.abs(residuals))), 3),
        "rmse": round(float(np.sqrt(np.mean(residuals**2))), 3),
        "naive_mae": round(float(np.mean(np.abs(test - naive))), 3),
        "interval_method": "90th percentile absolute holdout residual; empirical, not calibrated coverage",
        "forecast": [
            {
                "date": (last + timedelta(days=i + 1)).isoformat(),
                "units": round(float(value), 2),
                "lower": round(max(0, float(value) - radius), 2),
                "upper": round(float(value) + radius, 2),
            }
            for i, value in enumerate(future)
        ],
        "limitations": "Aggregate observed sales proxy demand; stockouts censor demand. Missing sampled days are treated as zero.",
    }


def anomalies(rows: list[dict]) -> list[dict]:
    if len(rows) < 5:
        return []
    values = np.array([float(r["revenue"]) for r in rows])
    median = np.median(values)
    mad = np.median(np.abs(values - median))
    if not mad:
        return []
    scores = 0.6745 * (values - median) / mad
    return [{**r, "robust_z": round(float(z), 3)} for r, z in zip(rows, scores, strict=True) if abs(z) > 3.5]


def association(rows: list[dict]) -> dict:
    if len(rows) < 4:
        return {"available": False, "reason": "Insufficient paired periods"}
    x, y = [r["late_days"] for r in rows], [r["stockout_rate"] for r in rows]
    if np.std(x) == 0 or np.std(y) == 0:
        return {"available": False, "reason": "No variation"}
    result = stats.pearsonr(x, y)
    interval = result.confidence_interval()
    return {
        "available": True,
        "pearson_r": float(result.statistic),
        "p_value": float(result.pvalue),
        "confidence_interval_95": [float(interval.low), float(interval.high)],
        "n": len(rows),
        "interpretation": "Association only; temporal dependence and confounders prevent causal attribution.",
    }
