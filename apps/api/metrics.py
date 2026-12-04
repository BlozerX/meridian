"""One definition per business metric; missing inputs are explicit."""

METRICS = {
    "revenue": {
        "formula": "SUM(revenue)",
        "unit": "INR",
        "meaning": "Gross recorded sales",
        "limitations": "Before returns and tax; synthetic common currency",
    },
    "gross_profit": {
        "formula": "SUM(revenue) - SUM(cost)",
        "unit": "INR",
        "meaning": "Revenue less COGS",
        "limitations": "Excludes operating expenses",
    },
    "gross_margin": {
        "formula": "(SUM(revenue)-SUM(cost))/NULLIF(SUM(revenue),0)",
        "unit": "ratio",
        "meaning": "Gross profit share",
        "limitations": "Null with zero revenue",
    },
    "average_order_value": {
        "formula": "SUM(revenue)/NULLIF(COUNT(*),0)",
        "unit": "INR",
        "meaning": "Revenue per sales record",
        "limitations": "Records model single-product orders",
    },
    "stockout_rate": {
        "formula": "AVG(CASE WHEN on_hand=0 THEN 1.0 ELSE 0.0 END)",
        "unit": "ratio",
        "meaning": "Zero-stock snapshot share",
        "limitations": "Sampled snapshots, not all SKU-days",
    },
    "return_rate": {
        "formula": "SUM(return_units)/NULLIF(SUM(sold_units),0)",
        "unit": "ratio",
        "meaning": "Returned unit share",
        "limitations": "Same-period measure, not cohort-adjusted",
    },
    "supplier_on_time_rate": {
        "formula": "AVG(CASE WHEN late_days=0 THEN 1.0 ELSE 0.0 END)",
        "unit": "ratio",
        "meaning": "Delivery punctuality",
        "limitations": "Unweighted by order size",
    },
    "inventory_turnover": {
        "formula": "period COGS / average inventory at cost",
        "unit": "turns",
        "meaning": "Inventory efficiency",
        "limitations": "Unavailable: sampled inventory is not a complete valuation",
    },
    "customer_acquisition_cost": {
        "formula": "acquisition spend / acquired customers",
        "unit": "INR",
        "meaning": "Acquisition efficiency",
        "limitations": "Unavailable: acquisition inputs not ingested",
    },
    "marketing_roi": {
        "formula": "(attributed gross profit - spend) / spend",
        "unit": "ratio",
        "meaning": "Incremental campaign return",
        "limitations": "Unavailable: attribution and spend not ingested",
    },
    "customer_satisfaction": {
        "formula": "SUM(rating) / COUNT(rating)",
        "unit": "score",
        "meaning": "Mean support rating",
        "limitations": "Unavailable: support ratings not ingested",
    },
}
