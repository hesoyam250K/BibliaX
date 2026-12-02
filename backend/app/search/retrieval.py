"""Hybrid retrieval combining pgvector semantic similarity and PostgreSQL FTS."""

from dataclasses import dataclass
from typing import Literal

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analytics.text_processing import tokenize_words
from app.core.config import get_settings
from app.db.models import Book, Edition, Verse, VerseEmbedding
from app.search.embeddings import EmbeddingProvider, SentenceTransformerEmbedder


SearchMode = Literal["hybrid", "semantic", "lexical"]


@dataclass(frozen=True)
class RetrievedPassage:
    verse_id: int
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
    semantic_score: float | None
    lexical_score: float | None
    combined_score: float
    match_type: SearchMode

    @property
    def citation(self) -> str:
        return f"[{self.edition_code} | {self.book_name} {self.chapter_number}:{self.verse_label}]"


def _resolve_scope(
    db: Session,
    edition_code: str | None,
    book_code: str | None,
) -> tuple[Edition, Book | None]:
    settings = get_settings()
    ed_code = (edition_code or settings.default_edition).strip().upper()
    edition = db.scalar(select(Edition).where(Edition.code == ed_code))
    if edition is None:
        raise LookupError(f"Bible edition '{ed_code}' was not found.")

    book: Book | None = None
    if book_code:
        b_code = book_code.strip().upper()
        book = db.scalar(
            select(Book).where(Book.edition_id == edition.id, Book.code == b_code)
        )
        if book is None:
            raise LookupError(f"Book '{b_code}' was not found in edition '{ed_code}'.")
    return edition, book


def _semantic_candidates_pg(
    db: Session,
    *,
    edition: Edition,
    book: Book | None,
    chapter: int | None,
    model_name: str,
    query_vec: list[float],
    candidate_limit: int,
) -> list[tuple[RetrievedPassage, int]]:
    distance = VerseEmbedding.embedding.cosine_distance(query_vec).label("distance")
    stmt = (
        select(
            Verse.id,
            Book.id,
            Book.code,
            Book.name,
            Verse.chapter_number,
            Verse.verse_number,
            Verse.verse_label,
            Verse.canonical_order,
            Verse.text_display,
            Verse.text_clean,
            distance,
        )
        .join(Verse, VerseEmbedding.verse_id == Verse.id)
        .join(Book, Verse.book_id == Book.id)
        .where(
            VerseEmbedding.edition_id == edition.id,
            VerseEmbedding.model_name == model_name,
        )
    )
    if book is not None:
        stmt = stmt.where(Verse.book_id == book.id)
    if chapter is not None:
        stmt = stmt.where(Verse.chapter_number == chapter)

    rows = db.execute(stmt.order_by(distance.asc()).limit(candidate_limit)).all()
    results: list[tuple[RetrievedPassage, int]] = []
    for rank, r in enumerate(rows, start=1):
        sim = max(0.0, min(1.0, 1.0 - float(r[10])))
        results.append(
            (
                RetrievedPassage(
                    verse_id=int(r[0]),
                    edition_code=edition.code,
                    book_id=int(r[1]),
                    book_code=str(r[2]),
                    book_name=str(r[3]),
                    chapter_number=int(r[4]),
                    verse_number=int(r[5]),
                    verse_label=str(r[6]),
                    canonical_order=int(r[7]),
                    text_display=str(r[8]),
                    text_clean=str(r[9]),
                    semantic_score=round(sim, 4),
                    lexical_score=None,
                    combined_score=round(sim, 4),
                    match_type="semantic",
                ),
                rank,
            )
        )
    return results


def _semantic_candidates_sqlite(
    db: Session,
    *,
    edition: Edition,
    book: Book | None,
    chapter: int | None,
    model_name: str,
    query_vec: list[float],
    candidate_limit: int,
) -> list[tuple[RetrievedPassage, int]]:
    stmt = (
        select(
            Verse.id,
            Book.id,
            Book.code,
            Book.name,
            Verse.chapter_number,
            Verse.verse_number,
            Verse.verse_label,
            Verse.canonical_order,
            Verse.text_display,
            Verse.text_clean,
            VerseEmbedding.embedding,
        )
        .join(Verse, VerseEmbedding.verse_id == Verse.id)
        .join(Book, Verse.book_id == Book.id)
        .where(
            VerseEmbedding.edition_id == edition.id,
            VerseEmbedding.model_name == model_name,
        )
    )
    if book is not None:
        stmt = stmt.where(Verse.book_id == book.id)
    if chapter is not None:
        stmt = stmt.where(Verse.chapter_number == chapter)

    q_arr = np.asarray(query_vec, dtype=np.float32)
    q_norm = float(np.linalg.norm(q_arr)) or 1.0

    scored: list[tuple[float, RetrievedPassage]] = []
    for r in db.execute(stmt).all():
        v_arr = np.asarray(r[10], dtype=np.float32)
        v_norm = float(np.linalg.norm(v_arr)) or 1.0
        sim = float(np.dot(q_arr, v_arr) / (q_norm * v_norm))
        sim = max(0.0, min(1.0, sim))
        scored.append(
            (
                sim,
                RetrievedPassage(
                    verse_id=int(r[0]),
                    edition_code=edition.code,
                    book_id=int(r[1]),
                    book_code=str(r[2]),
                    book_name=str(r[3]),
                    chapter_number=int(r[4]),
                    verse_number=int(r[5]),
                    verse_label=str(r[6]),
                    canonical_order=int(r[7]),
                    text_display=str(r[8]),
                    text_clean=str(r[9]),
                    semantic_score=round(sim, 4),
                    lexical_score=None,
                    combined_score=round(sim, 4),
                    match_type="semantic",
                ),
            )
        )

    scored.sort(key=lambda item: (-item[0], item[1].canonical_order))
    return [
        (passage, rank)
        for rank, (_sim, passage) in enumerate(scored[:candidate_limit], start=1)
    ]


def _lexical_candidates_pg(
    db: Session,
    *,
    edition: Edition,
    book: Book | None,
    chapter: int | None,
    query: str,
    candidate_limit: int,
) -> list[tuple[RetrievedPassage, int]]:
    ts_vec = func.to_tsvector("english", Verse.text_clean)
    ts_query = func.plainto_tsquery("english", query)
    rank_expr = func.ts_rank_cd(ts_vec, ts_query).label("fts_rank")

    stmt = (
        select(
            Verse.id,
            Book.id,
            Book.code,
            Book.name,
            Verse.chapter_number,
            Verse.verse_number,
            Verse.verse_label,
            Verse.canonical_order,
            Verse.text_display,
            Verse.text_clean,
            rank_expr,
        )
        .join(Book, Verse.book_id == Book.id)
        .where(
            Verse.edition_id == edition.id,
            ts_vec.op("@@")(ts_query),
        )
    )
    if book is not None:
        stmt = stmt.where(Verse.book_id == book.id)
    if chapter is not None:
        stmt = stmt.where(Verse.chapter_number == chapter)

    rows = db.execute(
        stmt.order_by(rank_expr.desc(), Verse.canonical_order.asc()).limit(candidate_limit)
    ).all()
    results: list[tuple[RetrievedPassage, int]] = []
    for idx, r in enumerate(rows, start=1):
        lex_score = round(float(r[10]), 4)
        results.append(
            (
                RetrievedPassage(
                    verse_id=int(r[0]),
                    edition_code=edition.code,
                    book_id=int(r[1]),
                    book_code=str(r[2]),
                    book_name=str(r[3]),
                    chapter_number=int(r[4]),
                    verse_number=int(r[5]),
                    verse_label=str(r[6]),
                    canonical_order=int(r[7]),
                    text_display=str(r[8]),
                    text_clean=str(r[9]),
                    semantic_score=None,
                    lexical_score=lex_score,
                    combined_score=lex_score,
                    match_type="lexical",
                ),
                idx,
            )
        )
    return results


def _lexical_candidates_sqlite(
    db: Session,
    *,
    edition: Edition,
    book: Book | None,
    chapter: int | None,
    query: str,
    candidate_limit: int,
) -> list[tuple[RetrievedPassage, int]]:
    q_tokens = set(tokenize_words(query, exclude_stopwords=True)) or set(
        tokenize_words(query, exclude_stopwords=False)
    )
    if not q_tokens:
        return []

    stmt = (
        select(
            Verse.id,
            Book.id,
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

    scored: list[tuple[float, RetrievedPassage]] = []
    for r in db.execute(stmt).all():
        v_tokens = set(tokenize_words(str(r[9]), exclude_stopwords=False))
        overlap = len(q_tokens & v_tokens)
        if overlap == 0:
            continue
        score = round(overlap / len(q_tokens), 4)
        scored.append(
            (
                score,
                RetrievedPassage(
                    verse_id=int(r[0]),
                    edition_code=edition.code,
                    book_id=int(r[1]),
                    book_code=str(r[2]),
                    book_name=str(r[3]),
                    chapter_number=int(r[4]),
                    verse_number=int(r[5]),
                    verse_label=str(r[6]),
                    canonical_order=int(r[7]),
                    text_display=str(r[8]),
                    text_clean=str(r[9]),
                    semantic_score=None,
                    lexical_score=score,
                    combined_score=score,
                    match_type="lexical",
                ),
            )
        )

    scored.sort(key=lambda item: (-item[0], item[1].canonical_order))
    return [
        (passage, rank)
        for rank, (_s, passage) in enumerate(scored[:candidate_limit], start=1)
    ]


def retrieve_passages(
    db: Session,
    *,
    query: str,
    edition_code: str | None = None,
    book_code: str | None = None,
    chapter: int | None = None,
    mode: SearchMode = "hybrid",
    limit: int = 10,
    embedder: EmbeddingProvider | None = None,
    min_semantic_score: float = 0.25,
) -> list[RetrievedPassage]:
    """
    Retrieve ranked biblical passages via semantic vector search, lexical FTS, or RRF hybrid.
    """
    cleaned_query = query.strip()
    if not cleaned_query:
        raise ValueError("Search query must not be empty.")
    if chapter is not None and not book_code:
        raise ValueError("Filtering by chapter requires book_code.")

    edition, book = _resolve_scope(db, edition_code, book_code)
    settings = get_settings()
    dialect = db.bind.dialect.name if db.bind is not None else "postgresql"
    candidate_limit = max(limit * 4, 24)

    semantic_hits: list[tuple[RetrievedPassage, int]] = []
    lexical_hits: list[tuple[RetrievedPassage, int]] = []

    if mode in ("hybrid", "semantic"):
        active_embedder = embedder or SentenceTransformerEmbedder()
        has_embeddings = db.scalar(
            select(VerseEmbedding.id)
            .where(
                VerseEmbedding.edition_id == edition.id,
                VerseEmbedding.model_name == active_embedder.model_name,
            )
            .limit(1)
        )
        if has_embeddings is not None:
            query_vec = active_embedder.embed_query(cleaned_query)
            if dialect == "postgresql":
                semantic_hits = _semantic_candidates_pg(
                    db,
                    edition=edition,
                    book=book,
                    chapter=chapter,
                    model_name=active_embedder.model_name,
                    query_vec=query_vec,
                    candidate_limit=candidate_limit,
                )
            else:
                semantic_hits = _semantic_candidates_sqlite(
                    db,
                    edition=edition,
                    book=book,
                    chapter=chapter,
                    model_name=active_embedder.model_name,
                    query_vec=query_vec,
                    candidate_limit=candidate_limit,
                )
            semantic_hits = [
                (p, rank)
                for p, rank in semantic_hits
                if (p.semantic_score or 0.0) >= min_semantic_score
            ]

    if mode in ("hybrid", "lexical"):
        if dialect == "postgresql":
            lexical_hits = _lexical_candidates_pg(
                db,
                edition=edition,
                book=book,
                chapter=chapter,
                query=cleaned_query,
                candidate_limit=candidate_limit,
            )
        else:
            lexical_hits = _lexical_candidates_sqlite(
                db,
                edition=edition,
                book=book,
                chapter=chapter,
                query=cleaned_query,
                candidate_limit=candidate_limit,
            )

    if mode == "semantic":
        return [p for p, _ in semantic_hits[:limit]]
    if mode == "lexical":
        return [p for p, _ in lexical_hits[:limit]]

    # Reciprocal Rank Fusion (RRF) combining semantic and lexical ranks
    rrf_k = 60.0
    by_verse: dict[int, dict[str, object]] = {}

    for passage, rank in semantic_hits:
        entry = by_verse.setdefault(
            passage.verse_id,
            {"passage": passage, "sem_rank": None, "lex_rank": None},
        )
        entry["sem_rank"] = rank
        entry["passage"] = passage

    for passage, rank in lexical_hits:
        existing = by_verse.get(passage.verse_id)
        if existing is None:
            by_verse[passage.verse_id] = {
                "passage": passage,
                "sem_rank": None,
                "lex_rank": rank,
            }
        else:
            prev: RetrievedPassage = existing["passage"]  # type: ignore[assignment]
            existing["lex_rank"] = rank
            existing["passage"] = RetrievedPassage(
                verse_id=prev.verse_id,
                edition_code=prev.edition_code,
                book_id=prev.book_id,
                book_code=prev.book_code,
                book_name=prev.book_name,
                chapter_number=prev.chapter_number,
                verse_number=prev.verse_number,
                verse_label=prev.verse_label,
                canonical_order=prev.canonical_order,
                text_display=prev.text_display,
                text_clean=prev.text_clean,
                semantic_score=prev.semantic_score,
                lexical_score=passage.lexical_score,
                combined_score=prev.combined_score,
                match_type="hybrid",
            )

    fused: list[RetrievedPassage] = []
    for entry in by_verse.values():
        p: RetrievedPassage = entry["passage"]  # type: ignore[assignment]
        sem_rank = entry["sem_rank"]
        lex_rank = entry["lex_rank"]
        score = 0.0
        if isinstance(sem_rank, int):
            score += 1.2 / (rrf_k + sem_rank)
        if isinstance(lex_rank, int):
            score += 1.0 / (rrf_k + lex_rank)
        mtype: SearchMode = (
            "hybrid"
            if isinstance(sem_rank, int) and isinstance(lex_rank, int)
            else ("semantic" if isinstance(sem_rank, int) else "lexical")
        )
        fused.append(
            RetrievedPassage(
                verse_id=p.verse_id,
                edition_code=p.edition_code,
                book_id=p.book_id,
                book_code=p.book_code,
                book_name=p.book_name,
                chapter_number=p.chapter_number,
                verse_number=p.verse_number,
                verse_label=p.verse_label,
                canonical_order=p.canonical_order,
                text_display=p.text_display,
                text_clean=p.text_clean,
                semantic_score=p.semantic_score,
                lexical_score=p.lexical_score,
                combined_score=round(score, 6),
                match_type=mtype,
            )
        )

    fused.sort(key=lambda p: (-p.combined_score, p.canonical_order))
    _ = settings  # keep config referenced cleanly
    return fused[:limit]
