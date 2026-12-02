"""Database-backed analytics service layer for BibliaX."""

from collections import OrderedDict, defaultdict
from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analytics.book_comparison import BookComparisonResult, compare_books
from app.analytics.passage_statistics import (
    BookStatisticsEntry,
    ChapterStatisticsEntry,
    DistributionSummary,
    compute_book_statistics,
    compute_chapter_statistics,
)
from app.analytics.phrase_analysis import PhraseAnalysisResult, analyze_phrase_matches
from app.analytics.text_processing import TOKENIZATION_METHOD, tokenize_words
from app.analytics.vocabulary import VocabularyAnalysisResult, compute_vocabulary_analysis
from app.analytics.word_frequency import WordFrequencyEntry, WordFrequencyResult, compute_word_frequencies
from app.core.config import get_settings
from app.db.models import Book, Chapter, Edition, Verse


class AnalyticsNotFoundError(LookupError):
    """Raised when a requested edition, book, or chapter does not exist."""


class AnalyticsValidationError(ValueError):
    """Raised when analytics query parameters are invalid."""


@dataclass(frozen=True)
class EditionOverviewResult:
    edition_code: str
    edition_name: str
    license_type: str
    book_count: int
    chapter_count: int
    verse_count: int
    section_book_counts: dict[str, int]
    total_words: int
    unique_words: int
    type_token_ratio: float
    avg_words_per_verse: float
    avg_verse_char_length: float
    exclude_stopwords: bool
    tokenization_method: str
    top_words: list[WordFrequencyEntry]


_OVERVIEW_CACHE: OrderedDict[tuple[str, str, bool, int], EditionOverviewResult] = OrderedDict()
_OVERVIEW_CACHE_MAX = 16


def clear_analytics_cache() -> None:
    """Clear in-memory analytics overview cache."""
    _OVERVIEW_CACHE.clear()


def _resolve_edition(db: Session, edition_code: str | None) -> Edition:
    code = (edition_code or get_settings().default_edition).strip().upper()
    edition = db.scalar(select(Edition).where(Edition.code == code))
    if edition is None:
        raise AnalyticsNotFoundError(f"Bible edition '{code}' was not found.")
    return edition


def _resolve_book(db: Session, edition_id: int, book_code: str) -> Book:
    code = book_code.strip().upper()
    book = db.scalar(
        select(Book).where(Book.edition_id == edition_id, Book.code == code)
    )
    if book is None:
        raise AnalyticsNotFoundError(f"Book '{code}' was not found in the selected edition.")
    return book


def _resolve_scope(
    db: Session,
    edition_code: str | None,
    book_code: str | None = None,
    chapter: int | None = None,
) -> tuple[Edition, Book | None]:
    edition = _resolve_edition(db, edition_code)
    if chapter is not None and not book_code:
        raise AnalyticsValidationError("Filtering by chapter requires book_code.")

    book: Book | None = None
    if book_code:
        book = _resolve_book(db, edition.id, book_code)
        if chapter is not None:
            chap_exists = db.scalar(
                select(Chapter.id).where(
                    Chapter.book_id == book.id,
                    Chapter.chapter_number == chapter,
                )
            )
            if chap_exists is None:
                raise AnalyticsNotFoundError(
                    f"Chapter {chapter} was not found in book '{book.code}'."
                )
    return edition, book


def _stream_verse_texts(
    db: Session,
    edition_id: int,
    book_id: int | None = None,
    chapter: int | None = None,
) -> Any:
    stmt = select(Verse.text_clean).where(Verse.edition_id == edition_id)
    if book_id is not None:
        stmt = stmt.where(Verse.book_id == book_id)
    if chapter is not None:
        stmt = stmt.where(Verse.chapter_number == chapter)
    stmt = stmt.order_by(Verse.canonical_order)
    return db.scalars(stmt).yield_per(2000)


def get_edition_overview(
    db: Session,
    *,
    edition_code: str | None = None,
    exclude_stopwords: bool = False,
    top_n: int = 10,
) -> EditionOverviewResult:
    """Compute high-level corpus metrics for an edition (cached by source checksum)."""
    edition = _resolve_edition(db, edition_code)
    cache_key = (edition.code, edition.source_checksum, exclude_stopwords, top_n)
    cached = _OVERVIEW_CACHE.get(cache_key)
    if cached is not None:
        _OVERVIEW_CACHE.move_to_end(cache_key)
        return cached

    book_count = db.scalar(select(func.count(Book.id)).where(Book.edition_id == edition.id)) or 0
    chapter_count = db.scalar(select(func.count(Chapter.id)).where(Chapter.edition_id == edition.id)) or 0
    verse_count = db.scalar(select(func.count(Verse.id)).where(Verse.edition_id == edition.id)) or 0
    avg_char_len = (
        db.scalar(
            select(func.avg(func.length(Verse.text_clean))).where(Verse.edition_id == edition.id)
        )
        or 0.0
    )

    section_rows = db.execute(
        select(Book.section, func.count(Book.id))
        .where(Book.edition_id == edition.id)
        .group_by(Book.section)
    ).all()
    section_counts = {str(sec): int(cnt) for sec, cnt in section_rows}

    freq_res = compute_word_frequencies(
        _stream_verse_texts(db, edition.id),
        exclude_stopwords=exclude_stopwords,
        order="most",
        min_frequency=1,
        limit=top_n,
        offset=0,
    )
    ttr = (
        round(freq_res.unique_tokens / freq_res.total_tokens, 6)
        if freq_res.total_tokens
        else 0.0
    )
    avg_words = round(freq_res.total_tokens / verse_count, 3) if verse_count else 0.0

    result = EditionOverviewResult(
        edition_code=edition.code,
        edition_name=edition.name,
        license_type=edition.license_type,
        book_count=int(book_count),
        chapter_count=int(chapter_count),
        verse_count=int(verse_count),
        section_book_counts=section_counts,
        total_words=freq_res.total_tokens,
        unique_words=freq_res.unique_tokens,
        type_token_ratio=ttr,
        avg_words_per_verse=avg_words,
        avg_verse_char_length=round(float(avg_char_len), 3),
        exclude_stopwords=exclude_stopwords,
        tokenization_method=TOKENIZATION_METHOD,
        top_words=freq_res.items,
    )

    _OVERVIEW_CACHE[cache_key] = result
    if len(_OVERVIEW_CACHE) > _OVERVIEW_CACHE_MAX:
        _OVERVIEW_CACHE.popitem(last=False)
    return result


def get_word_frequencies(
    db: Session,
    *,
    edition_code: str | None = None,
    book_code: str | None = None,
    chapter: int | None = None,
    exclude_stopwords: bool = False,
    order: str = "most",
    min_frequency: int = 1,
    limit: int = 50,
    offset: int = 0,
) -> tuple[Edition, Book | None, WordFrequencyResult]:
    """Compute word frequency rankings within an edition, book, or chapter."""
    edition, book = _resolve_scope(db, edition_code, book_code, chapter)
    texts = _stream_verse_texts(
        db,
        edition.id,
        book_id=book.id if book else None,
        chapter=chapter,
    )
    res = compute_word_frequencies(
        texts,
        exclude_stopwords=exclude_stopwords,
        order=order,
        min_frequency=min_frequency,
        limit=limit,
        offset=offset,
    )
    return edition, book, res


def get_vocabulary_metrics(
    db: Session,
    *,
    edition_code: str | None = None,
    book_code: str | None = None,
    chapter: int | None = None,
    exclude_stopwords: bool = False,
) -> tuple[Edition, Book | None, VocabularyAnalysisResult]:
    """Compute vocabulary richness and distribution metrics for a corpus scope."""
    edition, book = _resolve_scope(db, edition_code, book_code, chapter)
    texts = _stream_verse_texts(
        db,
        edition.id,
        book_id=book.id if book else None,
        chapter=chapter,
    )
    res = compute_vocabulary_analysis(texts, exclude_stopwords=exclude_stopwords)
    return edition, book, res


def get_books_statistics(
    db: Session,
    *,
    edition_code: str | None = None,
    section: str | None = None,
    exclude_stopwords: bool = False,
) -> tuple[Edition, list[BookStatisticsEntry], DistributionSummary]:
    """Compute per-book passage statistics and across-book distribution summary."""
    edition = _resolve_edition(db, edition_code)
    book_stmt = select(
        Book.id,
        Book.code,
        Book.name,
        Book.section,
        Book.book_order,
        Book.chapter_count,
    ).where(Book.edition_id == edition.id)
    if section:
        book_stmt = book_stmt.where(Book.section == section)
    book_rows = [
        (int(r[0]), str(r[1]), str(r[2]), str(r[3]), int(r[4]), int(r[5]))
        for r in db.execute(book_stmt.order_by(Book.book_order)).all()
    ]
    if not book_rows:
        return edition, [], compute_book_statistics([], [])[1]

    book_ids = [b[0] for b in book_rows]
    verse_stmt = (
        select(Verse.book_id, Verse.text_clean)
        .where(Verse.edition_id == edition.id, Verse.book_id.in_(book_ids))
        .order_by(Verse.canonical_order)
    )
    verse_rows = (
        (int(row[0]), str(row[1]))
        for row in db.execute(verse_stmt).yield_per(2000)
    )
    entries, dist = compute_book_statistics(
        book_rows, verse_rows, exclude_stopwords=exclude_stopwords
    )
    return edition, entries, dist


def get_chapters_statistics(
    db: Session,
    *,
    edition_code: str | None = None,
    book_code: str | None = None,
    exclude_stopwords: bool = False,
) -> tuple[Edition, Book | None, list[ChapterStatisticsEntry], DistributionSummary]:
    """Compute per-chapter passage statistics for an edition or specific book."""
    edition, book = _resolve_scope(db, edition_code, book_code, None)
    chap_stmt = (
        select(
            Chapter.id,
            Chapter.book_id,
            Book.code,
            Book.name,
            Chapter.chapter_number,
            Chapter.chapter_label,
        )
        .join(Book, Chapter.book_id == Book.id)
        .where(Chapter.edition_id == edition.id)
    )
    if book is not None:
        chap_stmt = chap_stmt.where(Chapter.book_id == book.id)
    chap_stmt = chap_stmt.order_by(Book.book_order, Chapter.chapter_number)
    chapter_rows = [
        (int(r[0]), int(r[1]), str(r[2]), str(r[3]), int(r[4]), str(r[5]))
        for r in db.execute(chap_stmt).all()
    ]
    if not chapter_rows:
        return edition, book, [], compute_chapter_statistics([], [])[1]

    verse_stmt = select(Verse.chapter_id, Verse.text_clean).where(
        Verse.edition_id == edition.id
    )
    if book is not None:
        verse_stmt = verse_stmt.where(Verse.book_id == book.id)
    verse_stmt = verse_stmt.order_by(Verse.canonical_order)
    verse_rows = (
        (int(row[0]), str(row[1]))
        for row in db.execute(verse_stmt).yield_per(2000)
    )
    entries, dist = compute_chapter_statistics(
        chapter_rows, verse_rows, exclude_stopwords=exclude_stopwords
    )
    return edition, book, entries, dist


def get_book_comparison(
    db: Session,
    *,
    edition_code: str | None = None,
    book_codes: list[str],
    exclude_stopwords: bool = False,
    top_n_words: int = 10,
) -> tuple[Edition, BookComparisonResult]:
    """Compare 2 to 10 books in an edition across lexical metrics and overlap."""
    edition = _resolve_edition(db, edition_code)
    normalized_codes: list[str] = []
    seen: set[str] = set()
    for raw in book_codes:
        c = raw.strip().upper()
        if c and c not in seen:
            seen.add(c)
            normalized_codes.append(c)

    if len(normalized_codes) < 2:
        raise AnalyticsValidationError("Provide at least two distinct book codes to compare.")
    if len(normalized_codes) > 10:
        raise AnalyticsValidationError("Cannot compare more than 10 books in one request.")

    books = db.scalars(
        select(Book)
        .where(Book.edition_id == edition.id, Book.code.in_(normalized_codes))
        .order_by(Book.book_order)
    ).all()
    found_map = {b.code: b for b in books}
    missing = [c for c in normalized_codes if c not in found_map]
    if missing:
        raise AnalyticsNotFoundError(
            f"Book code(s) not found in edition '{edition.code}': {', '.join(missing)}"
        )

    ordered_books = [found_map[c] for c in normalized_codes]
    book_records = [
        (b.id, b.code, b.name, b.section, b.chapter_count) for b in ordered_books
    ]
    book_ids = [b.id for b in ordered_books]
    code_by_id = {b.id: b.code for b in ordered_books}

    verses_by_book: dict[str, list[str]] = defaultdict(list)
    rows = db.execute(
        select(Verse.book_id, Verse.text_clean)
        .where(Verse.edition_id == edition.id, Verse.book_id.in_(book_ids))
        .order_by(Verse.canonical_order)
    ).all()
    for b_id, text_clean in rows:
        verses_by_book[code_by_id[int(b_id)]].append(str(text_clean))

    comparison = compare_books(
        book_records,
        verses_by_book,
        exclude_stopwords=exclude_stopwords,
        top_n_words=top_n_words,
    )
    return edition, comparison


def search_phrase_analytics(
    db: Session,
    *,
    phrase: str,
    edition_code: str | None = None,
    book_code: str | None = None,
    chapter: int | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[Edition, Book | None, PhraseAnalysisResult]:
    """Perform SQL-prefiltered, word-boundary-exact phrase counting and reference retrieval."""
    edition, book = _resolve_scope(db, edition_code, book_code, chapter)
    needle = tokenize_words(phrase, exclude_stopwords=False)
    if not needle:
        raise AnalyticsValidationError(
            "Query phrase must contain at least one alphanumeric word."
        )

    stmt = (
        select(
            Verse.id,
            Verse.book_id,
            Book.code,
            Book.name,
            Verse.chapter_number,
            Verse.verse_number,
            Verse.verse_label,
            Verse.canonical_order,
            Verse.text_display,
            Verse.text_clean,
        )
        .join(Book, Verse.book_id == Book.id)
        .where(Verse.edition_id == edition.id)
    )
    if book is not None:
        stmt = stmt.where(Verse.book_id == book.id)
    if chapter is not None:
        stmt = stmt.where(Verse.chapter_number == chapter)

    # SQL pre-filter: require every normalized token substring (handles internal punctuation)
    # Wait: if a token has apostrophe (e.g. "god's"), SQL text_clean may hold curly "god’s",
    # so pre-filter on the longest apostrophe-free segment of each token!
    for tok in set(needle):
        segment = max(tok.split("'"), key=len)
        if segment:
            stmt = stmt.where(Verse.text_clean.ilike(f"%{segment}%"))

    stmt = stmt.order_by(Verse.canonical_order)
    candidates = (
        (
            int(r[0]),
            int(r[1]),
            str(r[2]),
            str(r[3]),
            int(r[4]),
            int(r[5]),
            str(r[6]),
            int(r[7]),
            str(r[8]),
            str(r[9]),
        )
        for r in db.execute(stmt).yield_per(1000)
    )
    result = analyze_phrase_matches(phrase, candidates, limit=limit, offset=offset)
    return edition, book, result
