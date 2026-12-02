from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.analytics.service import (
    AnalyticsNotFoundError,
    AnalyticsValidationError,
    get_book_comparison,
    get_books_statistics,
    get_chapters_statistics,
    get_edition_overview,
    get_vocabulary_metrics,
    get_word_frequencies,
    search_phrase_analytics,
)
from app.analytics.text_processing import TOKENIZATION_METHOD
from app.api.analytics_schemas import (
    AnalyticsOverviewResponse,
    BookComparisonProfileSchema,
    BookComparisonResponse,
    BookStatisticsItem,
    BookStatisticsListResponse,
    ChapterStatisticsItem,
    ChapterStatisticsListResponse,
    DistributionSummarySchema,
    FrequencyBucketSchema,
    PairwiseBookOverlapSchema,
    PhraseAnalysisResponse,
    PhraseMatchItem,
    VocabularyResponse,
    WordFrequencyItem,
    WordFrequencyResponse,
)
from app.db.session import get_db

router = APIRouter(prefix="/api/v1/analytics", tags=["bibliax-analytics"])


def _handle_analytics_error(exc: Exception) -> HTTPException:
    if isinstance(exc, AnalyticsNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, AnalyticsValidationError):
        return HTTPException(status_code=422, detail=str(exc))
    return HTTPException(status_code=400, detail=str(exc))


@router.get("/overview", response_model=AnalyticsOverviewResponse)
def analytics_overview(
    edition: str | None = Query(default=None, min_length=1, max_length=32),
    exclude_stopwords: bool = Query(default=False),
    top_n: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
) -> AnalyticsOverviewResponse:
    """Return high-level deterministic corpus statistics for an edition."""
    try:
        res = get_edition_overview(
            db, edition_code=edition, exclude_stopwords=exclude_stopwords, top_n=top_n
        )
    except (AnalyticsNotFoundError, AnalyticsValidationError) as exc:
        raise _handle_analytics_error(exc) from exc

    return AnalyticsOverviewResponse(
        edition_code=res.edition_code,
        edition_name=res.edition_name,
        license_type=res.license_type,
        book_count=res.book_count,
        chapter_count=res.chapter_count,
        verse_count=res.verse_count,
        section_book_counts=res.section_book_counts,
        total_words=res.total_words,
        unique_words=res.unique_words,
        type_token_ratio=res.type_token_ratio,
        avg_words_per_verse=res.avg_words_per_verse,
        avg_verse_char_length=res.avg_verse_char_length,
        exclude_stopwords=res.exclude_stopwords,
        tokenization_method=res.tokenization_method,
        top_words=[WordFrequencyItem.model_validate(w) for w in res.top_words],
    )


@router.get("/words", response_model=WordFrequencyResponse)
def analytics_words(
    edition: str | None = Query(default=None, min_length=1, max_length=32),
    book_code: str | None = Query(default=None, min_length=2, max_length=16),
    chapter: int | None = Query(default=None, ge=1),
    exclude_stopwords: bool = Query(default=False),
    order: Literal["most", "least"] = Query(default="most"),
    min_frequency: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> WordFrequencyResponse:
    """Return ranked word frequencies, counts, and percentage shares."""
    try:
        ed, book, res = get_word_frequencies(
            db,
            edition_code=edition,
            book_code=book_code,
            chapter=chapter,
            exclude_stopwords=exclude_stopwords,
            order=order,
            min_frequency=min_frequency,
            limit=limit,
            offset=offset,
        )
    except (AnalyticsNotFoundError, AnalyticsValidationError) as exc:
        raise _handle_analytics_error(exc) from exc

    return WordFrequencyResponse(
        edition_code=ed.code,
        book_code=book.code if book else None,
        chapter=chapter,
        exclude_stopwords=exclude_stopwords,
        order=order,
        min_frequency=min_frequency,
        total_tokens=res.total_tokens,
        unique_tokens=res.unique_tokens,
        total=res.filtered_unique_tokens,
        limit=limit,
        offset=offset,
        tokenization_method=TOKENIZATION_METHOD,
        items=[WordFrequencyItem.model_validate(w) for w in res.items],
    )


@router.get("/vocabulary", response_model=VocabularyResponse)
def analytics_vocabulary(
    edition: str | None = Query(default=None, min_length=1, max_length=32),
    book_code: str | None = Query(default=None, min_length=2, max_length=16),
    chapter: int | None = Query(default=None, ge=1),
    exclude_stopwords: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> VocabularyResponse:
    """Return vocabulary size, lexical diversity, and frequency-bucket distribution."""
    try:
        ed, book, res = get_vocabulary_metrics(
            db,
            edition_code=edition,
            book_code=book_code,
            chapter=chapter,
            exclude_stopwords=exclude_stopwords,
        )
    except (AnalyticsNotFoundError, AnalyticsValidationError) as exc:
        raise _handle_analytics_error(exc) from exc

    return VocabularyResponse(
        edition_code=ed.code,
        book_code=book.code if book else None,
        chapter=chapter,
        exclude_stopwords=exclude_stopwords,
        tokenization_method=TOKENIZATION_METHOD,
        total_words=res.total_words,
        unique_words=res.unique_words,
        type_token_ratio=res.type_token_ratio,
        root_ttr=res.root_ttr,
        hapax_legomena_count=res.hapax_legomena_count,
        hapax_ratio=res.hapax_ratio,
        mean_word_length=res.mean_word_length,
        median_word_frequency=res.median_word_frequency,
        distribution_buckets=[
            FrequencyBucketSchema.model_validate(b) for b in res.distribution_buckets
        ],
    )


@router.get("/books", response_model=BookStatisticsListResponse)
def analytics_books(
    edition: str | None = Query(default=None, min_length=1, max_length=32),
    section: Literal["OT", "NT", "DC"] | None = Query(default=None),
    exclude_stopwords: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=150),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> BookStatisticsListResponse:
    """Return per-book word/verse counts, averages, and across-book distributions."""
    try:
        ed, entries, dist = get_books_statistics(
            db,
            edition_code=edition,
            section=section,
            exclude_stopwords=exclude_stopwords,
        )
    except (AnalyticsNotFoundError, AnalyticsValidationError) as exc:
        raise _handle_analytics_error(exc) from exc

    sliced = entries[offset : offset + limit]
    return BookStatisticsListResponse(
        edition_code=ed.code,
        section=section,
        exclude_stopwords=exclude_stopwords,
        word_count_distribution=DistributionSummarySchema.model_validate(dist),
        total=len(entries),
        limit=limit,
        offset=offset,
        items=[BookStatisticsItem.model_validate(b) for b in sliced],
    )


@router.get("/books/compare", response_model=BookComparisonResponse)
def analytics_books_compare(
    books: list[str] = Query(..., description="Book codes to compare (comma-separated or repeated)."),
    edition: str | None = Query(default=None, min_length=1, max_length=32),
    exclude_stopwords: bool = Query(default=False),
    top_n_words: int = Query(default=10, ge=1, le=30),
    db: Session = Depends(get_db),
) -> BookComparisonResponse:
    """Compare 2 to 10 books across word counts, diversity, top terms, and overlap."""
    parsed_codes: list[str] = []
    for item in books:
        parsed_codes.extend(part.strip() for part in item.split(",") if part.strip())

    try:
        ed, res = get_book_comparison(
            db,
            edition_code=edition,
            book_codes=parsed_codes,
            exclude_stopwords=exclude_stopwords,
            top_n_words=top_n_words,
        )
    except (AnalyticsNotFoundError, AnalyticsValidationError) as exc:
        raise _handle_analytics_error(exc) from exc

    return BookComparisonResponse(
        edition_code=ed.code,
        exclude_stopwords=exclude_stopwords,
        tokenization_method=TOKENIZATION_METHOD,
        books=[
            BookComparisonProfileSchema(
                book_id=b.book_id,
                book_code=b.book_code,
                book_name=b.book_name,
                section=b.section,
                chapter_count=b.chapter_count,
                verse_count=b.verse_count,
                total_words=b.total_words,
                unique_words=b.unique_words,
                type_token_ratio=b.type_token_ratio,
                root_ttr=b.root_ttr,
                avg_words_per_verse=b.avg_words_per_verse,
                top_words=[WordFrequencyItem.model_validate(w) for w in b.top_words],
            )
            for b in res.books
        ],
        pairwise_overlaps=[
            PairwiseBookOverlapSchema.model_validate(ov) for ov in res.pairwise_overlaps
        ],
        common_vocabulary_count=res.common_vocabulary_count,
        common_vocabulary_sample=res.common_vocabulary_sample,
    )


@router.get("/chapters", response_model=ChapterStatisticsListResponse)
def analytics_chapters(
    edition: str | None = Query(default=None, min_length=1, max_length=32),
    book_code: str | None = Query(default=None, min_length=2, max_length=16),
    exclude_stopwords: bool = Query(default=False),
    limit: int = Query(default=200, ge=1, le=1500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> ChapterStatisticsListResponse:
    """Return per-chapter word/verse statistics and distributions."""
    try:
        ed, book, entries, dist = get_chapters_statistics(
            db,
            edition_code=edition,
            book_code=book_code,
            exclude_stopwords=exclude_stopwords,
        )
    except (AnalyticsNotFoundError, AnalyticsValidationError) as exc:
        raise _handle_analytics_error(exc) from exc

    sliced = entries[offset : offset + limit]
    return ChapterStatisticsListResponse(
        edition_code=ed.code,
        book_code=book.code if book else None,
        exclude_stopwords=exclude_stopwords,
        word_count_distribution=DistributionSummarySchema.model_validate(dist),
        total=len(entries),
        limit=limit,
        offset=offset,
        items=[ChapterStatisticsItem.model_validate(c) for c in sliced],
    )


@router.get("/phrases", response_model=PhraseAnalysisResponse)
def analytics_phrases(
    q: str = Query(..., min_length=1, max_length=200),
    edition: str | None = Query(default=None, min_length=1, max_length=32),
    book_code: str | None = Query(default=None, min_length=2, max_length=16),
    chapter: int | None = Query(default=None, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> PhraseAnalysisResponse:
    """Search exact word or multi-word phrases and return counts and references."""
    try:
        ed, book, res = search_phrase_analytics(
            db,
            phrase=q,
            edition_code=edition,
            book_code=book_code,
            chapter=chapter,
            limit=limit,
            offset=offset,
        )
    except (AnalyticsNotFoundError, AnalyticsValidationError) as exc:
        raise _handle_analytics_error(exc) from exc

    return PhraseAnalysisResponse(
        edition_code=ed.code,
        book_code=book.code if book else None,
        chapter=chapter,
        query_phrase=res.query_phrase,
        normalized_tokens=res.normalized_tokens,
        total_occurrences=res.total_occurrences,
        matching_verses_count=res.matching_verses_count,
        limit=limit,
        offset=offset,
        items=[PhraseMatchItem.model_validate(m) for m in res.matches],
    )
