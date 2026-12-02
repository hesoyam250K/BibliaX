from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "unavailable"]
    edition_count: int
    detail: str | None = None


class EditionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    source_id: str
    name: str
    language: str
    dialect: str | None
    source_name: str
    source_url: str
    source_checksum: str
    license_type: str
    license_notes: str | None
    versification: str
    imported_at: datetime
    book_count: int
    verse_count: int


class EditionListResponse(BaseModel):
    items: list[EditionSummary]
    total: int
    limit: int
    offset: int


class ChapterSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    chapter_number: int
    chapter_label: str
    superscription: str | None
    verse_count: int


class BookSummary(BaseModel):
    id: int
    edition_id: int
    edition_code: str
    code: str
    book_order: int
    name: str
    long_name: str | None
    short_name: str | None
    section: str
    chapter_count: int
    verse_count: int


class BookListResponse(BaseModel):
    items: list[BookSummary]
    total: int
    limit: int
    offset: int


class BookDetailResponse(BookSummary):
    chapters: list[ChapterSummary]


class VerseItem(BaseModel):
    id: int
    edition_id: int
    edition_code: str
    book_id: int
    book_code: str
    book_name: str
    chapter_number: int
    verse_number: int
    verse_label: str
    canonical_order: int
    text_display: str
    text_clean: str
    metadata_json: dict[str, Any] | None = None


class VerseListResponse(BaseModel):
    items: list[VerseItem]
    total: int
    limit: int
    offset: int
