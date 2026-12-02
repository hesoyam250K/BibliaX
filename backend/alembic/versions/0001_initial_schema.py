"""Initial schema for editions, books, chapters, and verses.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-02 00:30:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0001_initial_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    dialect = op.get_bind().dialect.name
    if dialect == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "editions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=False),
        sa.Column("dialect", sa.String(length=64), nullable=True),
        sa.Column("source_name", sa.String(length=128), nullable=False),
        sa.Column("source_url", sa.String(length=512), nullable=False),
        sa.Column("source_checksum", sa.String(length=128), nullable=False),
        sa.Column("license_type", sa.String(length=128), nullable=False),
        sa.Column("license_notes", sa.Text(), nullable=True),
        sa.Column("versification", sa.String(length=64), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_editions_code", "editions", ["code"], unique=True)

    op.create_table(
        "books",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("edition_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("book_order", sa.Integer(), nullable=False),
        sa.Column("file_prefix", sa.String(length=16), nullable=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("long_name", sa.String(length=255), nullable=True),
        sa.Column("short_name", sa.String(length=64), nullable=True),
        sa.Column("section", sa.String(length=16), nullable=False),
        sa.Column("chapter_count", sa.Integer(), nullable=False),
        sa.Column("verse_count", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["edition_id"], ["editions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("edition_id", "code", name="uq_books_edition_code"),
        sa.UniqueConstraint("edition_id", "book_order", name="uq_books_edition_order"),
    )
    op.create_index(
        "ix_books_edition_section_order",
        "books",
        ["edition_id", "section", "book_order"],
        unique=False,
    )

    op.create_table(
        "chapters",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("edition_id", sa.Integer(), nullable=False),
        sa.Column("book_id", sa.Integer(), nullable=False),
        sa.Column("chapter_number", sa.Integer(), nullable=False),
        sa.Column("chapter_label", sa.String(length=32), nullable=False),
        sa.Column("superscription", sa.Text(), nullable=True),
        sa.Column("verse_count", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["book_id"], ["books.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["edition_id"], ["editions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("book_id", "chapter_number", name="uq_chapters_book_number"),
    )
    op.create_index(
        "ix_chapters_edition_book_number",
        "chapters",
        ["edition_id", "book_id", "chapter_number"],
        unique=False,
    )

    op.create_table(
        "verses",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("edition_id", sa.Integer(), nullable=False),
        sa.Column("book_id", sa.Integer(), nullable=False),
        sa.Column("chapter_id", sa.Integer(), nullable=False),
        sa.Column("chapter_number", sa.Integer(), nullable=False),
        sa.Column("verse_number", sa.Integer(), nullable=False),
        sa.Column("verse_label", sa.String(length=32), nullable=False),
        sa.Column("canonical_order", sa.Integer(), nullable=False),
        sa.Column("text_display", sa.Text(), nullable=False),
        sa.Column("text_clean", sa.Text(), nullable=False),
        sa.Column("raw_usfm", sa.Text(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(["book_id"], ["books.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["chapter_id"], ["chapters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["edition_id"], ["editions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("chapter_id", "verse_label", name="uq_verses_chapter_label"),
        sa.UniqueConstraint("edition_id", "canonical_order", name="uq_verses_edition_canonical"),
    )
    op.create_index(
        "ix_verses_edition_book_chapter_verse",
        "verses",
        ["edition_id", "book_id", "chapter_number", "verse_number"],
        unique=False,
    )
    if dialect == "postgresql":
        op.execute(
            "CREATE INDEX ix_verses_text_clean_fts ON verses "
            "USING gin (to_tsvector('english', text_clean))"
        )


def downgrade() -> None:
    dialect = op.get_bind().dialect.name
    if dialect == "postgresql":
        op.execute("DROP INDEX IF EXISTS ix_verses_text_clean_fts")
    op.drop_index("ix_verses_edition_book_chapter_verse", table_name="verses")
    op.drop_table("verses")
    op.drop_index("ix_chapters_edition_book_number", table_name="chapters")
    op.drop_table("chapters")
    op.drop_index("ix_books_edition_section_order", table_name="books")
    op.drop_table("books")
    op.drop_index("ix_editions_code", table_name="editions")
    op.drop_table("editions")
