import argparse
import json
import random
from datetime import date
from sqlalchemy import select
from apps.api.models import Product, Session, Store
from pipelines.ingest import ingest


def produce(session, batch: str, count: int = 100, seed: int = 1):
    rng = random.Random(seed)
    stores = session.scalars(select(Store)).all()
    products = session.scalars(select(Product)).all()
    events = []
    for i in range(count):
        store, product = rng.choice(stores), rng.choice(products)
        units = rng.randint(1, 5)
        events.append({"kind": "sales", "id": f"{batch}-{i}", "date": date.today().isoformat(), "region": store.region, "store_id": store.id, "product_id": product.id, "units": units, "revenue": round(units * product.price, 2), "cost": round(units * product.cost, 2)})
    return events


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch", required=True)
    parser.add_argument("--count", type=int, default=100)
    args = parser.parse_args()
    with Session() as session:
        print(json.dumps(ingest(session, produce(session, args.batch, args.count))))
