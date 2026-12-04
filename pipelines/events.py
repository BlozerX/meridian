import argparse
import json
import random
from datetime import date
from sqlalchemy import select
from apps.api.models import Product, Sale, Session, Store
from pipelines.ingest import ingest


def produce(session, batch: str, count: int = 100, seed: int = 1, kind: str = "sales"):
    rng = random.Random(seed)
    stores = session.scalars(select(Store)).all()
    products = session.scalars(select(Product)).all()
    events = []
    for i in range(count):
        store, product = rng.choice(stores), rng.choice(products)
        units = rng.randint(1, 5)
        common = {
            "kind": kind,
            "id": f"{batch}-{i}",
            "date": date.today().isoformat(),
            "region": store.region,
        }
        if kind == "sales":
            common.update(
                store_id=store.id,
                product_id=product.id,
                units=units,
                revenue=round(units * product.price, 2),
                cost=round(units * product.cost, 2),
            )
        elif kind == "inventory":
            common.update(
                store_id=store.id,
                product_id=product.id,
                on_hand=rng.randint(0, 20),
                demand=units,
                lost_units=0,
            )
        elif kind == "deliveries":
            common.update(
                supplier_id=product.supplier_id,
                late_days=rng.randint(0, 10),
                order_value=round(product.cost * units * 5, 2),
            )
        elif kind == "returns":
            sale = session.scalars(select(Sale).order_by(Sale.id).offset(i).limit(1)).first()
            if not sale:
                break
            common.update(region=sale.region, sale_id=sale.id, product_id=sale.product_id, units=1)
        else:
            raise ValueError("Unknown event kind")
        events.append(common)
    return events


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch", required=True)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--kind", choices=["sales", "inventory", "deliveries", "returns"], default="sales")
    args = parser.parse_args()
    with Session() as session:
        print(json.dumps(ingest(session, produce(session, args.batch, args.count, kind=args.kind))))
