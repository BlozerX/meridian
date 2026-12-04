"""Provision a SELECT-only role and fail-closed warehouse RLS for PostgreSQL."""

from psycopg import sql
from apps.api.config import settings
from apps.api.models import engine
from apps.api.sql import TABLES


def provision_reader():
    if engine.dialect.name != "postgresql":
        return
    password = settings().readonly_password
    if len(password) < 24:
        raise ValueError("READONLY_PASSWORD must contain at least 24 characters")
    with engine.begin() as connection:
        # psycopg SQL composition quotes identifiers/literals without interpolating secrets into logs.
        cursor = connection.connection.driver_connection.cursor()
        cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = 'meridian_reader'")
        if cursor.fetchone() is None:
            cursor.execute("CREATE ROLE meridian_reader LOGIN NOSUPERUSER NOBYPASSRLS")
        cursor.execute(sql.SQL("ALTER ROLE meridian_reader PASSWORD {}").format(sql.Literal(password)))
        cursor.execute("GRANT USAGE ON SCHEMA public TO meridian_reader")
        for name, model in TABLES.items():
            cursor.execute(sql.SQL("GRANT SELECT ON {} TO meridian_reader").format(sql.Identifier(name)))
            if hasattr(model, "region"):
                cursor.execute(
                    sql.SQL("ALTER TABLE {} ENABLE ROW LEVEL SECURITY").format(sql.Identifier(name))
                )
                cursor.execute(
                    sql.SQL("ALTER TABLE {} FORCE ROW LEVEL SECURITY").format(sql.Identifier(name))
                )
                cursor.execute(
                    sql.SQL("DROP POLICY IF EXISTS meridian_scope ON {}").format(sql.Identifier(name))
                )
                cursor.execute(
                    sql.SQL(
                        "CREATE POLICY meridian_scope ON {} FOR SELECT TO meridian_reader USING (current_setting('meridian.region', true) = '__all__' OR region = current_setting('meridian.region', true))"
                    ).format(sql.Identifier(name))
                )
        cursor.close()
