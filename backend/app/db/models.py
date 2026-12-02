from datetime import datetime, timezone
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Edition(Base):
    """A distinct Bible translation/edition with provenance and license metadata."""

    __tablename__ = "editions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    source_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    language: Mapped[str] = mapped_column(String(16), nullable=False)
    dialect: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source_name: Mapped[str] = mapped_column(String(128), nullable=False)
    source_url: Mapped[str] = mapped_column(String(512), nullable=False)
    source_checksum: Mapped[str] = mapped_column(String(128), nullable=False)
    license_type: Mapped[str] = mapped_column(String(128), nullable=False)
    license_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    versification: Mapped[str] = mapped_column(String(64), nullable=False)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )

    books: Mapped[list["Book"]] = relationship(
        back_populates="edition", cascade="all, delete-orphan", order_by="Book.book_order"
    )
    chapters: Mapped[list["Chapter"]] = relationship(
        back_populates="edition", cascade="all, delete-orphan"
    )
    verses: Mapped[list["Verse"]] = relationship(
        back_populates="edition", cascade="all, delete-orphan"
    )


class Book(Base):
    """A biblical book scoped to a specific edition."""

    __tablename__ = "books"
    __table_args__ = (
        UniqueConstraint("edition_id", "code", name="uq_books_edition_code"),
        UniqueConstraint("edition_id", "book_order", name="uq_books_edition_order"),
        Index("ix_books_edition_section_order", "edition_id", "section", "book_order"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    edition_id: Mapped[int] = mapped_column(
        ForeignKey("editions.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(16), nullable=False)
    book_order: Mapped[int] = mapped_column(Integer, nullable=False)
    file_prefix: Mapped[str | None] = mapped_column(String(16), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    long_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    short_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    section: Mapped[str] = mapped_column(String(16), nullable=False)
    chapter_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    verse_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    edition: Mapped["Edition"] = relationship(back_populates="books")
    chapters: Mapped[list["Chapter"]] = relationship(
        back_populates="book",
        cascade="all, delete-orphan",
        order_by="Chapter.chapter_number",
    )
    verses: Mapped[list["Verse"]] = relationship(
        back_populates="book", cascade="all, delete-orphan"
    )


class Chapter(Base):
    """A chapter within an edition-scoped book."""

    __tablename__ = "chapters"
    __table_args__ = (
        UniqueConstraint("book_id", "chapter_number", name="uq_chapters_book_number"),
        Index("ix_chapters_edition_book_number", "edition_id", "book_id", "chapter_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    edition_id: Mapped[int] = mapped_column(
        ForeignKey("editions.id", ondelete="CASCADE"), nullable=False
    )
    book_id: Mapped[int] = mapped_column(
        ForeignKey("books.id", ondelete="CASCADE"), nullable=False
    )
    chapter_number: Mapped[int] = mapped_column(Integer, nullable=False)
    chapter_label: Mapped[str] = mapped_column(String(32), nullable=False)
    superscription: Mapped[str | None] = mapped_column(Text, nullable=True)
    verse_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    edition: Mapped["Edition"] = relationship(back_populates="chapters")
    book: Mapped["Book"] = relationship(back_populates="chapters")
    verses: Mapped[list["Verse"]] = relationship(
        back_populates="chapter",
        cascade="all, delete-orphan",
        order_by="Verse.verse_number",
    )


class Verse(Base):
    """An individual verse linked to its edition, book, and chapter."""

    __tablename__ = "verses"
    __table_args__ = (
        UniqueConstraint("chapter_id", "verse_label", name="uq_verses_chapter_label"),
        UniqueConstraint("edition_id", "canonical_order", name="uq_verses_edition_canonical"),
        Index(
            "ix_verses_edition_book_chapter_verse",
            "edition_id",
            "book_id",
            "chapter_number",
            "verse_number",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    edition_id: Mapped[int] = mapped_column(
        ForeignKey("editions.id", ondelete="CASCADE"), nullable=False
    )
    book_id: Mapped[int] = mapped_column(
        ForeignKey("books.id", ondelete="CASCADE"), nullable=False
    )
    chapter_id: Mapped[int] = mapped_column(
        ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False
    )
    chapter_number: Mapped[int] = mapped_column(Integer, nullable=False)
    verse_number: Mapped[int] = mapped_column(Integer, nullable=False)
    verse_label: Mapped[str] = mapped_column(String(32), nullable=False)
    canonical_order: Mapped[int] = mapped_column(Integer, nullable=False)
    text_display: Mapped[str] = mapped_column(Text, nullable=False)
    text_clean: Mapped[str] = mapped_column(Text, nullable=False)
    raw_usfm: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    edition: Mapped["Edition"] = relationship(back_populates="verses")
    book: Mapped["Book"] = relationship(back_populates="verses")
    chapter: Mapped["Chapter"] = relationship(back_populates="verses")
    embeddings: Mapped[list["VerseEmbedding"]] = relationship(
        back_populates="verse", cascade="all, delete-orphan"
    )


class VerseEmbedding(Base):
    """Dense vector embedding for a verse under a specific embedding model."""

    __tablename__ = "verse_embeddings"
    __table_args__ = (
        UniqueConstraint(
            "verse_id", "model_name", name="uq_verse_embeddings_verse_model"
        ),
        Index("ix_verse_embeddings_edition_model", "edition_id", "model_name"),
        Index("ix_verse_embeddings_book_model", "book_id", "model_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    edition_id: Mapped[int] = mapped_column(
        ForeignKey("editions.id", ondelete="CASCADE"), nullable=False
    )
    book_id: Mapped[int] = mapped_column(
        ForeignKey("books.id", ondelete="CASCADE"), nullable=False
    )
    chapter_id: Mapped[int] = mapped_column(
        ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False
    )
    verse_id: Mapped[int] = mapped_column(
        ForeignKey("verses.id", ondelete="CASCADE"), nullable=False
    )
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    dimension: Mapped[int] = mapped_column(Integer, nullable=False, default=384)
    text_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    embedding: Mapped[list[float]] = mapped_column(
        Vector(384).with_variant(JSON(), "sqlite"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )

    verse: Mapped["Verse"] = relationship(back_populates="embeddings")
