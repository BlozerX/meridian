"""Persistent pgvector column for PostgreSQL deployments."""

from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
        op.execute("ALTER TABLE chunks ADD COLUMN vector_embedding vector(384)")
        op.execute(
            "CREATE INDEX chunks_vector_hnsw ON chunks USING hnsw (vector_embedding vector_cosine_ops)"
        )


def downgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE chunks DROP COLUMN vector_embedding")
