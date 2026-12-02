"""Sentence-transformer embedding generation and pgvector storage pipeline."""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import threading
import time
from typing import Any, Protocol

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Edition, Verse, VerseEmbedding


class EmbeddingProvider(Protocol):
    """Protocol for dense text embedding models."""

    model_name: str
    dimension: int

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        ...

    def embed_query(self, query: str) -> list[float]:
        ...


@dataclass(frozen=True)
class EmbeddingJobReport:
    edition_code: str
    model_name: str
    dimension: int
    total_verses: int
    embeddable_verses: int
    embedded_new: int
    updated_existing: int
    skipped_existing: int
    skipped_empty: int
    duration_seconds: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EmbeddingStatus:
    edition_code: str
    model_name: str
    dimension: int
    total_verses: int
    embeddable_verses: int
    embedded_verses: int
    coverage_percent: float


_MODEL_LOCK = threading.Lock()
_LOADED_MODELS: dict[str, Any] = {}


class SentenceTransformerEmbedder:
    """Lazy, process-cached SentenceTransformer wrapper."""

    def __init__(self, model_name: str | None = None, expected_dimension: int | None = None) -> None:
        settings = get_settings()
        self.model_name = model_name or settings.embedding_model
        self.dimension = expected_dimension or settings.embedding_dimension

    def _get_model(self) -> Any:
        with _MODEL_LOCK:
            model = _LOADED_MODELS.get(self.model_name)
            if model is None:
                from sentence_transformers import SentenceTransformer

                try:
                    model = SentenceTransformer(
                        self.model_name, local_files_only=True
                    )
                except Exception:
                    model = SentenceTransformer(self.model_name)
                dim_fn = getattr(model, "get_embedding_dimension", None) or getattr(
                    model, "get_sentence_embedding_dimension", None
                )
                actual_dim = dim_fn() if callable(dim_fn) else None
                if actual_dim is not None and int(actual_dim) != self.dimension:
                    raise ValueError(
                        f"Embedding model '{self.model_name}' produces {actual_dim} dimensions, "
                        f"expected {self.dimension}."
                    )
                _LOADED_MODELS[self.model_name] = model
            return model

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model = self._get_model()
        vectors = model.encode(
            texts,
            batch_size=min(len(texts), 64),
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        return [vec.tolist() for vec in vectors]

    def embed_query(self, query: str) -> list[float]:
        text = query.strip()
        if "bge-" in self.model_name.lower():
            text = f"Represent this sentence for searching relevant passages: {text}"
        return self.embed_texts([text])[0]


def compute_text_checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def get_embedding_status(
    db: Session,
    *,
    edition_code: str | None = None,
    model_name: str | None = None,
) -> EmbeddingStatus:
    """Return verse embedding coverage metrics for an edition and model."""
    settings = get_settings()
    code = (edition_code or settings.default_edition).strip().upper()
    active_model = model_name or settings.embedding_model

    edition = db.scalar(select(Edition).where(Edition.code == code))
    if edition is None:
        raise LookupError(f"Bible edition '{code}' was not found.")

    total_verses = db.scalar(
        select(func.count(Verse.id)).where(Verse.edition_id == edition.id)
    ) or 0
    embeddable_verses = db.scalar(
        select(func.count(Verse.id)).where(
            Verse.edition_id == edition.id,
            Verse.text_clean != "",
        )
    ) or 0
    embedded_verses = db.scalar(
        select(func.count(VerseEmbedding.id)).where(
            VerseEmbedding.edition_id == edition.id,
            VerseEmbedding.model_name == active_model,
        )
    ) or 0

    coverage = (
        round((embedded_verses / embeddable_verses) * 100.0, 2)
        if embeddable_verses
        else 0.0
    )
    return EmbeddingStatus(
        edition_code=edition.code,
        model_name=active_model,
        dimension=settings.embedding_dimension,
        total_verses=int(total_verses),
        embeddable_verses=int(embeddable_verses),
        embedded_verses=int(embedded_verses),
        coverage_percent=coverage,
    )


def embed_edition_verses(
    db: Session,
    *,
    edition_code: str | None = None,
    embedder: EmbeddingProvider | None = None,
    batch_size: int | None = None,
    max_verses: int | None = None,
    progress_callback: Callable[[int, int], None] | None = None,
) -> EmbeddingJobReport:
    """
    Generate and store pgvector embeddings for an edition in idempotent batches.

    Skips verses with empty text_clean and verses already embedded with the same
    model_name and text_checksum so repeated runs never create duplicates.
    """
    started = time.perf_counter()
    settings = get_settings()
    code = (edition_code or settings.default_edition).strip().upper()
    active_embedder = embedder or SentenceTransformerEmbedder()
    effective_batch = batch_size or settings.embedding_batch_size

    if active_embedder.dimension != settings.embedding_dimension:
        raise ValueError(
            f"Embedder dimension ({active_embedder.dimension}) does not match "
            f"configured vector column dimension ({settings.embedding_dimension})."
        )

    edition = db.scalar(select(Edition).where(Edition.code == code))
    if edition is None:
        raise LookupError(f"Bible edition '{code}' was not found.")

    existing_rows = db.execute(
        select(VerseEmbedding.verse_id, VerseEmbedding.text_checksum).where(
            VerseEmbedding.edition_id == edition.id,
            VerseEmbedding.model_name == active_embedder.model_name,
        )
    ).all()
    existing_checksums = {int(r[0]): str(r[1]) for r in existing_rows}

    verse_rows = db.execute(
        select(
            Verse.id,
            Verse.book_id,
            Verse.chapter_id,
            Verse.text_clean,
        )
        .where(Verse.edition_id == edition.id)
        .order_by(Verse.canonical_order)
    ).all()

    total_verses = len(verse_rows)
    skipped_empty = 0
    skipped_existing = 0
    pending: list[tuple[int, int, int, str, str, bool]] = []

    for v_id, b_id, c_id, text_clean in verse_rows:
        cleaned = (text_clean or "").strip()
        if not cleaned:
            skipped_empty += 1
            continue
        checksum = compute_text_checksum(cleaned)
        prev = existing_checksums.get(int(v_id))
        if prev == checksum:
            skipped_existing += 1
            continue
        is_update = prev is not None
        pending.append((int(v_id), int(b_id), int(c_id), cleaned, checksum, is_update))

    if max_verses is not None:
        pending = pending[:max_verses]

    embeddable_verses = total_verses - skipped_empty
    embedded_new = 0
    updated_existing = 0
    dialect = db.bind.dialect.name if db.bind is not None else "postgresql"

    total_pending = len(pending)
    for start in range(0, total_pending, effective_batch):
        chunk = pending[start : start + effective_batch]
        texts = [row[3] for row in chunk]
        vectors = active_embedder.embed_texts(texts)

        if len(vectors) != len(chunk):
            raise RuntimeError("Embedding provider returned unexpected vector count.")

        now = datetime.now(timezone.utc)
        if dialect == "postgresql":
            payloads = []
            for (v_id, b_id, c_id, _txt, checksum, is_update), vec in zip(chunk, vectors):
                if len(vec) != active_embedder.dimension:
                    raise ValueError(
                        f"Vector dimension mismatch: expected {active_embedder.dimension}, got {len(vec)}"
                    )
                if is_update:
                    updated_existing += 1
                else:
                    embedded_new += 1
                payloads.append(
                    {
                        "edition_id": edition.id,
                        "book_id": b_id,
                        "chapter_id": c_id,
                        "verse_id": v_id,
                        "model_name": active_embedder.model_name,
                        "dimension": active_embedder.dimension,
                        "text_checksum": checksum,
                        "embedding": vec,
                        "created_at": now,
                    }
                )
            stmt = pg_insert(VerseEmbedding).values(payloads)
            stmt = stmt.on_conflict_do_update(
                constraint="uq_verse_embeddings_verse_model",
                set_={
                    "text_checksum": stmt.excluded.text_checksum,
                    "embedding": stmt.excluded.embedding,
                    "dimension": stmt.excluded.dimension,
                    "created_at": stmt.excluded.created_at,
                },
            )
            db.execute(stmt)
        else:
            for (v_id, b_id, c_id, _txt, checksum, is_update), vec in zip(chunk, vectors):
                if len(vec) != active_embedder.dimension:
                    raise ValueError(
                        f"Vector dimension mismatch: expected {active_embedder.dimension}, got {len(vec)}"
                    )
                if is_update:
                    row_obj = db.scalar(
                        select(VerseEmbedding).where(
                            VerseEmbedding.verse_id == v_id,
                            VerseEmbedding.model_name == active_embedder.model_name,
                        )
                    )
                    if row_obj is not None:
                        row_obj.text_checksum = checksum
                        row_obj.embedding = vec
                        row_obj.dimension = active_embedder.dimension
                        row_obj.created_at = now
                    updated_existing += 1
                else:
                    db.add(
                        VerseEmbedding(
                            edition_id=edition.id,
                            book_id=b_id,
                            chapter_id=c_id,
                            verse_id=v_id,
                            model_name=active_embedder.model_name,
                            dimension=active_embedder.dimension,
                            text_checksum=checksum,
                            embedding=vec,
                            created_at=now,
                        )
                    )
                    embedded_new += 1

        db.commit()
        if progress_callback is not None:
            progress_callback(min(start + len(chunk), total_pending), total_pending)

    return EmbeddingJobReport(
        edition_code=edition.code,
        model_name=active_embedder.model_name,
        dimension=active_embedder.dimension,
        total_verses=total_verses,
        embeddable_verses=embeddable_verses,
        embedded_new=embedded_new,
        updated_existing=updated_existing,
        skipped_existing=skipped_existing,
        skipped_empty=skipped_empty,
        duration_seconds=round(time.perf_counter() - started, 3),
    )
