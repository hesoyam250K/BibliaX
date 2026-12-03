"""Hybrid retrieval combining explicit scripture reference lookup, pgvector, and FTS."""

from dataclasses import dataclass
import re
from typing import Literal

import numpy as np
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.analytics.text_processing import tokenize_words
from app.core.config import get_settings
from app.db.models import Book, Edition, Verse, VerseEmbedding
from app.search.embeddings import EmbeddingProvider, SentenceTransformerEmbedder


SearchMode = Literal["hybrid", "semantic", "lexical"]
MatchType = Literal["reference", "hybrid", "semantic", "lexical"]

_BOOK_ALIASES: dict[str, str] = {
    "psalm": "PSA",
    "psalms": "PSA",
    "psa": "PSA",
    "ps": "PSA",
    "song of solomon": "SNG",
    "song of songs": "SNG",
    "canticles": "SNG",
    "ecclesiasticus": "SIR",
    "sirach": "SIR",
    "gen": "GEN",
    "exod": "EXO",
    "exo": "EXO",
    "lev": "LEV",
    "num": "NUM",
    "deut": "DEU",
    "deu": "DEU",
    "josh": "JOS",
    "judg": "JDG",
    "1 sam": "1SA",
    "2 sam": "2SA",
    "1 kings": "1KI",
    "2 kings": "2KI",
    "1 chr": "1CH",
    "2 chr": "2CH",
    "neh": "NEH",
    "prov": "PRO",
    "pro": "PRO",
    "eccl": "ECC",
    "isa": "ISA",
    "jer": "JER",
    "ezek": "EZK",
    "dan": "DAN",
    "matt": "MAT",
    "mat": "MAT",
    "mk": "MRK",
    "lk": "LUK",
    "jn": "JHN",
    "rom": "ROM",
    "1 cor": "1CO",
    "2 cor": "2CO",
    "gal": "GAL",
    "eph": "EPH",
    "phil": "PHP",
    "col": "COL",
    "1 thess": "1TH",
    "2 thess": "2TH",
    "1 tim": "1TI",
    "2 tim": "2TI",
    "heb": "HEB",
    "jas": "JAS",
    "1 pet": "1PE",
    "2 pet": "2PE",
    "1 jn": "1JN",
    "2 jn": "2JN",
    "3 jn": "3JN",
    "rev": "REV",
}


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
    match_type: MatchType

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


def _resolve_explicit_references(
    db: Session,
    *,
    edition: Edition,
    scoped_book: Book | None,
    scoped_chapter: int | None,
    query: str,
    limit: int,
) -> list[RetrievedPassage]:
    """Detect explicit Bible references (e.g., Genesis 1:1-3, John 1, Psalm 23:1) in query."""
    books = db.execute(
        select(Book.id, Book.code, Book.name, Book.short_name).where(
            Book.edition_id == edition.id
        )
    ).all()
    if not books:
        return []

    by_code: dict[str, tuple[int, str, str]] = {}
    name_to_code: dict[str, str] = {}
    for b_id, b_code, b_name, b_short in books:
        code_u = str(b_code).upper()
        by_code[code_u] = (int(b_id), code_u, str(b_name))
        name_to_code[str(b_name).lower()] = code_u
        name_to_code[code_u.lower()] = code_u
        if b_short:
            name_to_code[str(b_short).lower()] = code_u

    for alias, target_code in _BOOK_ALIASES.items():
        if target_code in by_code and alias not in name_to_code:
            name_to_code[alias] = target_code

    sorted_names = sorted(name_to_code.keys(), key=len, reverse=True)
    if not sorted_names:
        return []

    books_pattern = "|".join(re.escape(n) for n in sorted_names)
    ref_re = re.compile(
        rf"\b({books_pattern})\s+(\d+)(?:\s*:\s*(\d+)(?:\s*[-–]\s*(\d+))?)?\b",
        re.IGNORECASE,
    )

    matches = list(ref_re.finditer(query))
    if not matches:
        return []

    collected: list[RetrievedPassage] = []
    seen_ids: set[int] = set()
    # Cap chapter-only references so multi-chapter comparisons leave room for other passages
    chapter_only_cap = max(2, min(4, limit // max(1, len(matches))))

    for m in matches:
        matched_book_key = m.group(1).lower()
        target_code = name_to_code.get(matched_book_key)
        if not target_code or target_code not in by_code:
            continue
        target_book_id, b_code, b_name = by_code[target_code]

        if scoped_book is not None and target_book_id != scoped_book.id:
            continue

        chap_num = int(m.group(2))
        if scoped_chapter is not None and chap_num != scoped_chapter:
            continue

        v_start = int(m.group(3)) if m.group(3) else None
        v_end = int(m.group(4)) if m.group(4) else v_start

        stmt = (
            select(
                Verse.id,
                Verse.chapter_number,
                Verse.verse_number,
                Verse.verse_label,
                Verse.canonical_order,
                Verse.text_display,
                Verse.text_clean,
            )
            .where(
                Verse.edition_id == edition.id,
                Verse.book_id == target_book_id,
                Verse.chapter_number == chap_num,
                Verse.text_clean != "",
            )
            .order_by(Verse.canonical_order.asc())
        )

        if v_start is not None and v_end is not None:
            lo, hi = min(v_start, v_end), max(v_start, v_end)
            range_lbl = f"{lo}-{hi}"
            stmt = stmt.where(
                or_(
                    Verse.verse_number.between(lo, hi),
                    Verse.verse_label == range_lbl,
                )
            ).limit(max(limit, hi - lo + 2))
        else:
            stmt = stmt.limit(chapter_only_cap)

        for r in db.execute(stmt).all():
            v_id = int(r[0])
            if v_id in seen_ids:
                continue
            seen_ids.add(v_id)
            collected.append(
                RetrievedPassage(
                    verse_id=v_id,
                    edition_code=edition.code,
                    book_id=target_book_id,
                    book_code=b_code,
                    book_name=b_name,
                    chapter_number=int(r[1]),
                    verse_number=int(r[2]),
                    verse_label=str(r[3]),
                    canonical_order=int(r[4]),
                    text_display=str(r[5]),
                    text_clean=str(r[6]),
                    semantic_score=None,
                    lexical_score=1.0,
                    combined_score=2.0,
                    match_type="reference",
                )
            )
            if len(collected) >= limit:
                return collected

    return collected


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


_QUERY_META_STOPWORDS: frozenset[str] = frozenset(
    {
        "explain",
        "compare",
        "contrast",
        "describe",
        "discuss",
        "discusses",
        "tell",
        "say",
        "says",
        "mean",
        "means",
        "list",
        "show",
        "find",
        "give",
        "mention",
        "mentions",
        "mentioned",
        "passage",
        "passages",
        "verse",
        "verses",
        "chapter",
        "chapters",
        "book",
        "books",
        "edition",
        "web",
        "times",
        "many",
        "much",
        "appear",
        "appears",
        "contain",
        "contains",
        "occurrence",
        "occurrences",
        "used",
        "use",
    }
)
_QUOTED_PHRASE_RE = re.compile(r"['\"]([^'\"]{2,80})['\"]")


def _extract_quoted_phrases(query: str) -> list[str]:
    return [m.strip() for m in _QUOTED_PHRASE_RE.findall(query) if m.strip()]


def _build_or_tsquery_terms(query: str) -> list[str]:
    """Extract sanitized non-stopword alphanumeric terms for OR-based FTS."""
    quoted = _extract_quoted_phrases(query)
    source_text = " ".join(quoted) if quoted else query
    tokens = tokenize_words(source_text, exclude_stopwords=True)
    if not tokens and not quoted:
        tokens = tokenize_words(source_text, exclude_stopwords=False)
    cleaned: list[str] = []
    seen: set[str] = set()
    for tok in tokens:
        part = re.sub(r"[^a-z0-9]", "", tok.split("'")[0])
        if (
            len(part) >= 2
            and not part.isdigit()
            and part not in _QUERY_META_STOPWORDS
            and part not in seen
        ):
            seen.add(part)
            cleaned.append(part)
        if len(cleaned) >= 12:
            break
    return cleaned


def _lexical_candidates_pg(
    db: Session,
    *,
    edition: Edition,
    book: Book | None,
    chapter: int | None,
    query: str,
    candidate_limit: int,
) -> list[tuple[RetrievedPassage, int]]:
    quoted_phrases = _extract_quoted_phrases(query)
    terms = _build_or_tsquery_terms(query)
    if not terms and not quoted_phrases:
        return []

    collected: list[tuple[RetrievedPassage, int]] = []
    seen_ids: set[int] = set()

    if quoted_phrases:
        phrase_conds = [Verse.text_clean.ilike(f"%{ph}%") for ph in quoted_phrases[:2]]
        p_stmt = (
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
            .where(Verse.edition_id == edition.id, or_(*phrase_conds))
        )
        if book is not None:
            p_stmt = p_stmt.where(Verse.book_id == book.id)
        if chapter is not None:
            p_stmt = p_stmt.where(Verse.chapter_number == chapter)

        for r in db.execute(p_stmt.order_by(Verse.canonical_order.asc()).limit(candidate_limit)).all():
            v_id = int(r[0])
            seen_ids.add(v_id)
            collected.append(
                (
                    RetrievedPassage(
                        verse_id=v_id,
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
                        lexical_score=1.0,
                        combined_score=1.0,
                        match_type="lexical",
                    ),
                    len(collected) + 1,
                )
            )

    if not terms or len(collected) >= candidate_limit:
        return collected[:candidate_limit]

    ts_expr_str = " | ".join(terms)
    ts_vec = func.to_tsvector("english", Verse.text_clean)
    ts_query = func.to_tsquery("english", ts_expr_str)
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
    for r in rows:
        v_id = int(r[0])
        if v_id in seen_ids:
            continue
        seen_ids.add(v_id)
        lex_score = round(float(r[10]), 4)
        collected.append(
            (
                RetrievedPassage(
                    verse_id=v_id,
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
                len(collected) + 1,
            )
        )
        if len(collected) >= candidate_limit:
            break
    return collected


def _lexical_candidates_sqlite(
    db: Session,
    *,
    edition: Edition,
    book: Book | None,
    chapter: int | None,
    query: str,
    candidate_limit: int,
) -> list[tuple[RetrievedPassage, int]]:
    q_tokens = set(_build_or_tsquery_terms(query)) or set(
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
    min_semantic_score: float | None = None,
) -> list[RetrievedPassage]:
    """
    Retrieve ranked biblical passages via explicit references, pgvector similarity, and OR-based FTS.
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
    effective_min_sem = (
        min_semantic_score
        if min_semantic_score is not None
        else settings.rag_min_semantic_score
    )

    reference_hits: list[RetrievedPassage] = []
    if mode == "hybrid":
        reference_hits = _resolve_explicit_references(
            db,
            edition=edition,
            scoped_book=book,
            scoped_chapter=chapter,
            query=cleaned_query,
            limit=limit,
        )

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
                if (p.semantic_score or 0.0) >= effective_min_sem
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
        by_verse[passage.verse_id] = {
            "passage": passage,
            "sem_rank": rank,
            "lex_rank": None,
        }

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
    ref_ids = {p.verse_id for p in reference_hits}
    for entry in by_verse.values():
        p: RetrievedPassage = entry["passage"]  # type: ignore[assignment]
        if p.verse_id in ref_ids:
            continue
        sem_rank = entry["sem_rank"]
        lex_rank = entry["lex_rank"]
        score = 0.0
        if isinstance(sem_rank, int):
            score += 1.2 / (rrf_k + sem_rank)
        if isinstance(lex_rank, int):
            score += 1.0 / (rrf_k + lex_rank)
        mtype: MatchType = (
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
    combined = list(reference_hits) + fused
    return combined[:limit]
