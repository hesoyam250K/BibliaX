from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.api.schemas import (
    BookDetailResponse,
    BookListResponse,
    BookSummary,
    ChapterSummary,
    EditionListResponse,
    EditionSummary,
    HealthResponse,
    VerseItem,
    VerseListResponse,
)
from app.db.models import Book, Chapter, Edition, Verse
from app.db.session import get_db

router = APIRouter(prefix="/api/v1", tags=["bibliax-v1"])


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Verify API availability and database connectivity."""
    try:
        db.execute(text("SELECT 1"))
        edition_count = db.scalar(select(func.count(Edition.id))) or 0
        return HealthResponse(status="ok", database="ok", edition_count=edition_count)
    except SQLAlchemyError as exc:
        return HealthResponse(
            status="degraded",
            database="unavailable",
            edition_count=0,
            detail=str(exc.__class__.__name__),
        )


@router.get("/editions", response_model=EditionListResponse)
def list_editions(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> EditionListResponse:
    """List ingested Bible editions with licensing and provenance metadata."""
    total = db.scalar(select(func.count(Edition.id))) or 0
    editions = db.scalars(
        select(Edition).order_by(Edition.id).limit(limit).offset(offset)
    ).all()

    items: list[EditionSummary] = []
    for ed in editions:
        book_count = db.scalar(select(func.count(Book.id)).where(Book.edition_id == ed.id)) or 0
        verse_count = db.scalar(select(func.count(Verse.id)).where(Verse.edition_id == ed.id)) or 0
        items.append(
            EditionSummary(
                id=ed.id,
                code=ed.code,
                source_id=ed.source_id,
                name=ed.name,
                language=ed.language,
                dialect=ed.dialect,
                source_name=ed.source_name,
                source_url=ed.source_url,
                source_checksum=ed.source_checksum,
                license_type=ed.license_type,
                license_notes=ed.license_notes,
                versification=ed.versification,
                imported_at=ed.imported_at,
                book_count=book_count,
                verse_count=verse_count,
            )
        )
    return EditionListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/books", response_model=BookListResponse)
def list_books(
    edition: str | None = Query(default=None, min_length=1, max_length=32),
    section: str | None = Query(default=None, pattern="^(OT|NT|DC)$"),
    limit: int = Query(default=100, ge=1, le=150),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> BookListResponse:
    """List books ordered canonically, optionally filtered by edition or section."""
    stmt = select(Book).join(Edition, Book.edition_id == Edition.id).options(joinedload(Book.edition))
    count_stmt = select(func.count(Book.id)).join(Edition, Book.edition_id == Edition.id)

    if edition:
        ed_code = edition.strip().upper()
        stmt = stmt.where(Edition.code == ed_code)
        count_stmt = count_stmt.where(Edition.code == ed_code)
    if section:
        stmt = stmt.where(Book.section == section)
        count_stmt = count_stmt.where(Book.section == section)

    total = db.scalar(count_stmt) or 0
    rows = db.scalars(
        stmt.order_by(Book.edition_id, Book.book_order).limit(limit).offset(offset)
    ).all()

    items = [
        BookSummary(
            id=b.id,
            edition_id=b.edition_id,
            edition_code=b.edition.code,
            code=b.code,
            book_order=b.book_order,
            name=b.name,
            long_name=b.long_name,
            short_name=b.short_name,
            section=b.section,
            chapter_count=b.chapter_count,
            verse_count=b.verse_count,
        )
        for b in rows
    ]
    return BookListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/books/{book_id}", response_model=BookDetailResponse)
def get_book(book_id: int, db: Session = Depends(get_db)) -> BookDetailResponse:
    """Retrieve a single book along with its ordered chapter summaries."""
    book = db.scalar(
        select(Book)
        .options(joinedload(Book.edition), joinedload(Book.chapters))
        .where(Book.id == book_id)
    )
    if book is None:
        raise HTTPException(status_code=404, detail=f"Book {book_id} not found")

    chapters = [
        ChapterSummary.model_validate(ch)
        for ch in sorted(book.chapters, key=lambda c: c.chapter_number)
    ]
    return BookDetailResponse(
        id=book.id,
        edition_id=book.edition_id,
        edition_code=book.edition.code,
        code=book.code,
        book_order=book.book_order,
        name=book.name,
        long_name=book.long_name,
        short_name=book.short_name,
        section=book.section,
        chapter_count=book.chapter_count,
        verse_count=book.verse_count,
        chapters=chapters,
    )


@router.get("/verses", response_model=VerseListResponse)
def list_verses(
    edition: str | None = Query(default=None, min_length=1, max_length=32),
    book_id: int | None = Query(default=None, ge=1),
    book_code: str | None = Query(default=None, min_length=2, max_length=16),
    chapter: int | None = Query(default=None, ge=1),
    q: str | None = Query(default=None, min_length=1, max_length=200),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> VerseListResponse:
    """Query verses with edition, book, chapter, text filter, and pagination."""
    if chapter is not None and book_id is None and book_code is None:
        raise HTTPException(
            status_code=422,
            detail="Filtering by chapter requires either book_id or book_code.",
        )

    base_stmt = (
        select(Verse)
        .join(Edition, Verse.edition_id == Edition.id)
        .join(Book, Verse.book_id == Book.id)
        .options(joinedload(Verse.edition), joinedload(Verse.book))
    )
    count_stmt = (
        select(func.count(Verse.id))
        .join(Edition, Verse.edition_id == Edition.id)
        .join(Book, Verse.book_id == Book.id)
    )

    filters = []
    if edition:
        filters.append(Edition.code == edition.strip().upper())
    if book_id is not None:
        filters.append(Verse.book_id == book_id)
    if book_code:
        filters.append(Book.code == book_code.strip().upper())
    if chapter is not None:
        filters.append(Verse.chapter_number == chapter)
    if q:
        filters.append(Verse.text_clean.ilike(f"%{q.strip()}%"))

    for f in filters:
        base_stmt = base_stmt.where(f)
        count_stmt = count_stmt.where(f)

    total = db.scalar(count_stmt) or 0
    rows = db.scalars(
        base_stmt.order_by(Verse.edition_id, Verse.canonical_order).limit(limit).offset(offset)
    ).all()

    items = [
        VerseItem(
            id=v.id,
            edition_id=v.edition_id,
            edition_code=v.edition.code,
            book_id=v.book_id,
            book_code=v.book.code,
            book_name=v.book.name,
            chapter_number=v.chapter_number,
            verse_number=v.verse_number,
            verse_label=v.verse_label,
            canonical_order=v.canonical_order,
            text_display=v.text_display,
            text_clean=v.text_clean,
            metadata_json=v.metadata_json,
        )
        for v in rows
    ]
    return VerseListResponse(items=items, total=total, limit=limit, offset=offset)
