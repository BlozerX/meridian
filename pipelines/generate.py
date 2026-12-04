"""Seeded synthetic retail model. Ground truth is written outside application storage."""

import argparse
import json
import math
import random
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import func, select

from apps.api.models import (
    Base,
    Delivery,
    Inventory,
    Product,
    Region,
    Return,
    Sale,
    Session,
    Store,
    Supplier,
    User,
    engine,
)
from apps.api.config import settings
from apps.api.security import passwords

REGIONS = ["South India", "North India", "Europe", "North America"]
SIZES = {"test": (8, 16, 4, 4), "dev": (32, 80, 12, 24), "full": (240, 1200, 60, 1450)}


def generate(session, size="dev", seed=42):
    rng = random.Random(seed)
    n_stores, n_products, n_suppliers, daily_samples = SIZES[size]
    if session.scalar(select(func.count()).select_from(Sale)):
        raise ValueError("Warehouse already seeded; use a new database for reproducible generation")
    session.add_all([Region(id=r, name=r) for r in REGIONS])
    session.flush()
    session.add_all([Supplier(id=i, name=f"Synthetic Supplier {i:03}") for i in range(1, n_suppliers + 1)])
    session.add_all(
        [Store(id=i, name=f"Store {i:03}", region=REGIONS[(i - 1) % 4]) for i in range(1, n_stores + 1)]
    )
    session.flush()
    products = []
    for i in range(1, n_products + 1):
        price = round(rng.uniform(2500, 80000), 2)
        products.append(
            {
                "id": i,
                "name": f"Device {i:04}",
                "category": ["Audio", "Computing", "Mobile", "Home"][(i - 1) % 4],
                "supplier_id": 1 + (i - 1) % n_suppliers,
                "price": price,
                "cost": round(price * rng.uniform(0.57, 0.78), 2),
            }
        )
    session.execute(Product.__table__.insert(), products)
    session.commit()
    sales, inventories, deliveries, returns = [], [], [], []
    for day in range(731):
        current = date(2024, 1, 1) + timedelta(days=day)
        stamp = current.isoformat()
        for j in range(daily_samples):
            store_id = 1 + rng.randrange(n_stores)
            region = REGIONS[(store_id - 1) % 4]
            product = products[rng.randrange(n_products)]
            incident = region == "South India" and date(2025, 10, 1) <= current <= date(2025, 11, 15)
            seasonal = 1 + 0.18 * math.sin(day * 2 * math.pi / 365) + (0.3 if current.month == 11 else 0)
            demand = max(1, round(rng.uniform(2, 9) * seasonal * (1.35 if incident else 1)))
            available = max(0, demand - rng.randint(3, 7)) if incident else demand + rng.randint(2, 14)
            units = min(demand, available)
            event_id = f"seed-{seed}-{day}-{j}"
            inventories.append(
                {
                    "id": event_id,
                    "date": stamp,
                    "region": region,
                    "store_id": store_id,
                    "product_id": product["id"],
                    "on_hand": max(0, available - units),
                    "demand": demand,
                    "lost_units": demand - units,
                }
            )
            if units:
                sales.append(
                    {
                        "id": event_id,
                        "date": stamp,
                        "region": region,
                        "store_id": store_id,
                        "product_id": product["id"],
                        "units": units,
                        "revenue": round(product["price"] * units, 2),
                        "cost": round(product["cost"] * units, 2),
                    }
                )
                defect = product["category"] == "Audio" and current.month == 9 and current.year == 2025
                if rng.random() < (0.22 if defect else 0.025):
                    returns.append(
                        {
                            "id": event_id,
                            "date": stamp,
                            "region": region,
                            "sale_id": event_id,
                            "product_id": product["id"],
                            "units": 1,
                            "reason": "defect" if defect else "customer return",
                        }
                    )
            if j % 5 == 0:
                deliveries.append(
                    {
                        "id": event_id,
                        "date": stamp,
                        "region": region,
                        "supplier_id": product["supplier_id"],
                        "late_days": rng.randint(5, 14) if incident else rng.choice([0, 0, 0, 1, 2]),
                        "order_value": round(product["cost"] * demand * 4, 2),
                    }
                )
        if day % 20 == 0 or day == 730:
            for model, rows in [
                (Sale, sales),
                (Inventory, inventories),
                (Delivery, deliveries),
                (Return, returns),
            ]:
                if rows:
                    session.execute(model.__table__.insert(), rows)
                    rows.clear()
            session.commit()
    return {
        "seed": seed,
        "size": size,
        "synthetic": True,
        "incidents": [
            {
                "region": "South India",
                "start": "2025-10-01",
                "end": "2025-11-15",
                "mechanism": "demand uplift and supply reduction; delayed deliveries",
            },
            {
                "category": "Audio",
                "start": "2025-09-01",
                "end": "2025-09-30",
                "mechanism": "defective batch raises returns",
            },
        ],
    }


def seed_users(session):
    password = settings().demo_password
    if len(password) < 12:
        raise ValueError("Set DEMO_PASSWORD to at least 12 characters")
    for name, role, region, department in [
        ("executive", "executive", None, "executive"),
        ("south", "regional", "South India", "operations"),
        ("finance", "finance", None, "finance"),
        ("operations", "operations", None, "operations"),
        ("admin", "admin", None, "admin"),
    ]:
        if not session.get(User, name):
            session.add(
                User(
                    id=name,
                    role=role,
                    region=region,
                    department=department,
                    password_hash=passwords.hash(password),
                )
            )
    session.commit()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--size", choices=SIZES, default="dev")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    Base.metadata.create_all(engine)
    with Session() as session:
        truth = generate(session, args.size, args.seed)
        seed_users(session)
        from pipelines.documents import seed_documents

        seed_documents(session)
    target = Path("data/generated")
    target.mkdir(parents=True, exist_ok=True)
    (target / "ground_truth.json").write_text(json.dumps(truth, indent=2))
    print(json.dumps(truth))


if __name__ == "__main__":
    main()
