from datetime import datetime, timezone

from sqlalchemy import JSON, CheckConstraint, ForeignKey, Index, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from apps.api.config import settings


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Base(DeclarativeBase):
    pass


class Region(Base):
    __tablename__ = "dim_region"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str]


class Store(Base):
    __tablename__ = "dim_store"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    region: Mapped[str] = mapped_column(ForeignKey("dim_region.id"), index=True)


class Supplier(Base):
    __tablename__ = "dim_supplier"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]


class Product(Base):
    __tablename__ = "dim_product"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    category: Mapped[str]
    supplier_id: Mapped[int] = mapped_column(ForeignKey("dim_supplier.id"))
    price: Mapped[float]
    cost: Mapped[float]


class Sale(Base):
    __tablename__ = "fact_sales"
    __table_args__ = (
        CheckConstraint("units > 0 AND revenue >= 0 AND cost >= 0"),
        Index("ix_sales_region_date", "region", "date"),
    )
    id: Mapped[str] = mapped_column(String, primary_key=True)
    date: Mapped[str] = mapped_column(String, index=True)
    region: Mapped[str] = mapped_column(ForeignKey("dim_region.id"))
    store_id: Mapped[int] = mapped_column(ForeignKey("dim_store.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("dim_product.id"))
    units: Mapped[int]
    revenue: Mapped[float]
    cost: Mapped[float]


class Inventory(Base):
    __tablename__ = "fact_inventory"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    date: Mapped[str] = mapped_column(String, index=True)
    region: Mapped[str] = mapped_column(ForeignKey("dim_region.id"), index=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("dim_store.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("dim_product.id"))
    on_hand: Mapped[int]
    demand: Mapped[int]
    lost_units: Mapped[int]


class Delivery(Base):
    __tablename__ = "fact_deliveries"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    date: Mapped[str] = mapped_column(String, index=True)
    region: Mapped[str] = mapped_column(ForeignKey("dim_region.id"), index=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("dim_supplier.id"))
    late_days: Mapped[int]
    order_value: Mapped[float]


class Return(Base):
    __tablename__ = "fact_returns"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    date: Mapped[str] = mapped_column(String, index=True)
    region: Mapped[str] = mapped_column(ForeignKey("dim_region.id"), index=True)
    sale_id: Mapped[str] = mapped_column(ForeignKey("fact_sales.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("dim_product.id"))
    units: Mapped[int]
    reason: Mapped[str]


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    password_hash: Mapped[str]
    role: Mapped[str]
    region: Mapped[str | None]
    department: Mapped[str]


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    title: Mapped[str]
    version: Mapped[int]
    digest: Mapped[str] = mapped_column(index=True)
    department: Mapped[str]
    region: Mapped[str | None]
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(default=now)


class Chunk(Base):
    __tablename__ = "chunks"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), index=True)
    ordinal: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list] = mapped_column(JSON)


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    started_at: Mapped[str] = mapped_column(default=now)
    status: Mapped[str]
    processed: Mapped[int]
    duplicates: Mapped[int]
    failed: Mapped[int]
    duration_ms: Mapped[float]
    watermark: Mapped[str | None]
    errors: Mapped[list] = mapped_column(JSON)


class Investigation(Base):
    __tablename__ = "investigations"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    question: Mapped[str]
    parent_id: Mapped[str | None]
    status: Mapped[str]
    state: Mapped[dict] = mapped_column(JSON, default=dict)
    events: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[str] = mapped_column(default=now)


class Audit(Base):
    __tablename__ = "audit"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[str]
    action: Mapped[str]
    resource: Mapped[str]
    created_at: Mapped[str] = mapped_column(default=now)


def make_engine(url: str):
    engine = create_engine(
        url, connect_args={"check_same_thread": False} if url.startswith("sqlite") else {}, pool_pre_ping=True
    )
    if url.startswith("sqlite"):
        from sqlalchemy import event

        @event.listens_for(engine, "connect")
        def sqlite_options(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("PRAGMA journal_mode=WAL")

    return engine


engine = make_engine(settings().database_url)
Session = sessionmaker(engine, expire_on_commit=False)
