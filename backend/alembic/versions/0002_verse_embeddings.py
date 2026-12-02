"""Add verse_embeddings table with pgvector HNSW index.

Revision ID: 0002_verse_embeddings
Revises: 0001_initial_schema
Create Date: 2026-12-02 16:00:00
"""
from typing import Sequence, Union

from alembic import op
from pgvector.sqlalchemy import Vector
import sqlalchemy as sa


revision: str = "0002_verse_embeddings"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    dialect = op.get_bind().dialect.name
    if dialect == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    embedding_type = (
        Vector(384) if dialect == "postgresql" else sa.JSON()
    )

    op.create_table(
        "verse_embeddings",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("edition_id", sa.Integer(), nullable=False),
        sa.Column("book_id", sa.Integer(), nullable=False),
        sa.Column("chapter_id", sa.Integer(), nullable=False),
        sa.Column("verse_id", sa.Integer(), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("dimension", sa.Integer(), nullable=False),
        sa.Column("text_checksum", sa.String(length=64), nullable=False),
        sa.Column("embedding", embedding_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["book_id"], ["books.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["chapter_id"], ["chapters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["edition_id"], ["editions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["verse_id"], ["verses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "verse_id", "model_name", name="uq_verse_embeddings_verse_model"
        ),
    )
    op.create_index(
        "ix_verse_embeddings_edition_model",
        "verse_embeddings",
        ["edition_id", "model_name"],
        unique=False,
    )
    op.create_index(
        "ix_verse_embeddings_book_model",
        "verse_embeddings",
        ["book_id", "model_name"],
        unique=False,
    )
    if dialect == "postgresql":
        op.execute(
            "CREATE INDEX ix_verse_embeddings_hnsw ON verse_embeddings "
            "USING hnsw (embedding vector_cosine_ops)"
        )


def downgrade() -> None:
    dialect = op.get_bind().dialect.name
    if dialect == "postgresql":
        op.execute("DROP INDEX IF EXISTS ix_verse_embeddings_hnsw")
    op.drop_index("ix_verse_embeddings_book_model", table_name="verse_embeddings")
    op.drop_index("ix_verse_embeddings_edition_model", table_name="verse_embeddings")
    op.drop_table("verse_embeddings")
