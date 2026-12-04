"""Untrusted SQL runs on an ephemeral, authorized snapshot with no host access."""

import sqlite3
import time

import sqlglot
from sqlglot import exp
from sqlalchemy import select, text
from sqlalchemy.orm import sessionmaker

from apps.api.models import Delivery, Inventory, Product, Return, Sale, Store, Supplier
from apps.api.security import Principal
from apps.api.config import settings
from apps.api.models import make_engine

ReadSession = (
    sessionmaker(make_engine(settings().readonly_database_url)) if settings().readonly_database_url else None
)

TABLES = {m.__tablename__: m for m in [Sale, Inventory, Delivery, Return, Store, Product, Supplier]}
OPERATIONS_TABLES = {"fact_inventory", "fact_deliveries", "dim_store", "dim_product", "dim_supplier"}
FUNCTIONS = {
    "SUM",
    "AVG",
    "COUNT",
    "MIN",
    "MAX",
    "LEAST",
    "GREATEST",
    "ROUND",
    "NULLIF",
    "COALESCE",
    "SUBSTRING",
    "ABS",
    "CAST",
    "AND",
    "OR",
}


def table_access(user: Principal) -> set[str]:
    return OPERATIONS_TABLES if user.role == "operations" else set(TABLES)


def validate_sql(sql: str, user: Principal) -> tuple[str, set[str]]:
    if len(sql) > 12000:
        raise ValueError("Query too long")
    statements = sqlglot.parse(sql, read="sqlite")
    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise ValueError("Exactly one SELECT is required")
    tree = statements[0]
    if (
        tree.find(exp.Into)
        or tree.find(exp.With)
        or tree.find(exp.Join)
        and any(j.args.get("kind") == "CROSS" for j in tree.find_all(exp.Join))
    ):
        raise ValueError("Unsupported query construct")
    tables = set()
    for table in tree.find_all(exp.Table):
        if table.db or table.catalog or table.name not in table_access(user):
            raise ValueError("Table access denied")
        tables.add(table.name)
    if not tables:
        raise ValueError("Warehouse table required")
    for function in tree.find_all(exp.Func):
        if not isinstance(function, (exp.Case, exp.If)) and function.sql_name().upper() not in FUNCTIONS:
            raise ValueError(f"Function not allowed: {function.sql_name()}")
    return tree.sql(dialect="sqlite"), tables


def execute_sql(session, user: Principal, sql: str, row_limit=500) -> dict:
    safe, tables = validate_sql(sql, user)
    if ReadSession:
        with ReadSession() as reader:
            reader.execute(
                text("SELECT set_config('meridian.region', :region, true)"),
                {"region": user.region or "__all__"},
            )
            reader.execute(text("SET LOCAL statement_timeout = '5s'"))
            return _execute_snapshot(reader, user, safe, tables, row_limit)
    return _execute_snapshot(session, user, safe, tables, row_limit)


def _execute_snapshot(session, user, safe, tables, row_limit):
    start = time.perf_counter()
    db = sqlite3.connect(":memory:")
    try:
        for name in tables:
            model = TABLES[name]
            query = select(model.__table__)
            if user.region and hasattr(model, "region"):
                query = query.where(model.region == user.region)
            columns = list(model.__table__.columns)
            definition = ", ".join(
                f'"{c.name}" {"REAL" if c.type.python_type in (float, int) else "TEXT"}' for c in columns
            )
            db.execute(f'CREATE TABLE "{name}" ({definition})')
            insert = f'INSERT INTO "{name}" VALUES ({",".join("?" for _ in columns)})'
            for partition in session.execute(query).partitions(5000):
                db.executemany(insert, [tuple(row) for row in partition])
        db.commit()
        db.execute("PRAGMA query_only=ON")
        deadline = time.perf_counter() + 3
        db.set_progress_handler(lambda: int(time.perf_counter() > deadline), 1000)
        cursor = db.execute(safe)
        rows = cursor.fetchmany(row_limit + 1)
        names = [c[0] for c in cursor.description]
        return {
            "sql": safe,
            "columns": names,
            "rows": [dict(zip(names, row, strict=True)) for row in rows[:row_limit]],
            "truncated": len(rows) > row_limit,
            "duration_ms": round((time.perf_counter() - start) * 1000, 2),
            "scope": user.region or "authorized enterprise",
            "source": "warehouse",
        }
    finally:
        db.close()
