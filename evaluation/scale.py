"""Measure the full synthetic profile independently from the serving database."""

import json
import tempfile
import time
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from apps.api.models import Base, Delivery, Inventory, Product, Return, Sale, Store, Supplier, make_engine
from pipelines.generate import generate


def main():
    with tempfile.TemporaryDirectory(prefix="meridian-scale-") as directory:
        engine = make_engine("sqlite:///" + str(Path(directory) / "scale.db"))
        Base.metadata.create_all(engine)
        started = time.perf_counter()
        with Session(engine) as session:
            generate(session, size="full", seed=42)
            duration = time.perf_counter() - started
            counts = {
                model.__tablename__: session.scalar(select(func.count()).select_from(model))
                for model in [Sale, Inventory, Delivery, Return, Store, Product, Supplier]
            }
        size = (Path(directory) / "scale.db").stat().st_size
        engine.dispose()
    assert counts["fact_sales"] >= 1_000_000
    result = {
        "profile": "full",
        "seed": 42,
        "counts": counts,
        "generation_seconds": duration,
        "sales_generated_per_second": counts["fact_sales"] / duration,
        "database_bytes": size,
        "interpretation": "Local bulk synthetic generation throughput; not transactional ingestion or distributed query performance.",
    }
    Path("evaluation/results/scale.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
