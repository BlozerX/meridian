"""Transactional, idempotent event ingestion with durable rejection records."""

import time
import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from apps.api.models import Delivery, Inventory, PipelineRun, Product, Return, Sale, Store, Supplier


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    kind: Literal["sales", "inventory", "deliveries", "returns"]
    id: str = Field(min_length=1, max_length=120)
    date: date
    region: Literal["South India", "North India", "Europe", "North America"]
    store_id: int | None = None
    product_id: int | None = None
    supplier_id: int | None = None
    sale_id: str | None = None
    units: int = Field(default=1, gt=0, le=100000)
    revenue: float = Field(default=0, ge=0)
    cost: float = Field(default=0, ge=0)
    on_hand: int = Field(default=0, ge=0)
    demand: int = Field(default=0, ge=0)
    lost_units: int = Field(default=0, ge=0)
    late_days: int = Field(default=0, ge=0, le=365)
    order_value: float = Field(default=0, ge=0)
    reason: str = "customer return"


MODELS = {"sales": Sale, "inventory": Inventory, "deliveries": Delivery, "returns": Return}


def ingest(session, events: list[dict]) -> dict:
    start = time.perf_counter()
    processed = duplicates = 0
    errors = []
    watermark = None
    # Resolve dimensions once per batch; never trust an event's declared region.
    stores = dict(session.execute(select(Store.id, Store.region)).all())
    products = set(session.scalars(select(Product.id)))
    suppliers = set(session.scalars(select(Supplier.id)))
    for raw in events:
        try:
            event = Event.model_validate(raw)
            model = MODELS[event.kind]
            if event.kind in {"sales", "inventory"} and stores.get(event.store_id) != event.region:
                raise ValueError("Store/region mismatch")
            if event.kind in {"sales", "inventory", "returns"} and event.product_id not in products:
                raise ValueError("Unknown product")
            if event.kind == "deliveries" and event.supplier_id not in suppliers:
                raise ValueError("Unknown supplier")
            if event.kind == "returns":
                sale = session.get(Sale, event.sale_id)
                if not sale or sale.region != event.region or sale.product_id != event.product_id:
                    raise ValueError("Return does not match sale")
                returned = session.scalar(
                    select(func.coalesce(func.sum(Return.units), 0)).where(
                        Return.sale_id == event.sale_id, Return.id != event.id
                    )
                )
                if event.units + returned > sale.units:
                    raise ValueError("Returned units exceed sale")
            values = event.model_dump(mode="json", exclude={"kind"})
            values = {c.name: values[c.name] for c in model.__table__.columns}
            existing = session.get(model, event.id)
            if existing:
                if any(getattr(existing, key) != value for key, value in values.items()):
                    raise ValueError("Conflicting event ID")
                duplicates += 1
                continue
            with session.begin_nested():
                session.add(model(**values))
                session.flush()
            processed += 1
            watermark = max(watermark or "", event.date.isoformat())
        except (ValidationError, ValueError, IntegrityError) as exc:
            errors.append({"id": str(raw.get("id", "unknown"))[:120], "error": type(exc).__name__})
    elapsed = (time.perf_counter() - start) * 1000
    result = {
        "id": str(uuid.uuid4()),
        "status": "partial" if errors else "succeeded",
        "processed": processed,
        "duplicates": duplicates,
        "failed": len(errors),
        "duration_ms": elapsed,
        "watermark": watermark,
        "errors": errors,
    }
    session.add(PipelineRun(**result))
    session.commit()
    return result
