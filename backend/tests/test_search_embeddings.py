"""Tests for M5 embedding generation, duplicate prevention, and hybrid retrieval."""

from datetime import datetime, timezone
import math

import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.models import Book, Chapter, Edition, Verse, VerseEmbedding
from app.search.embeddings import embed_edition_verses, get_embedding_status
from app.search.retrieval import retrieve_passages


class DeterministicMockEmbedder:
    """Fast 384-dim deterministic topic-sensitive embedder for unit tests."""

    model_name = "BAAI/bge-small-en-v1.5"
    dimension = 384

    def _encode_one(self, text: str) -> list[float]:
        lowered = text.lower()
        vec = [0.0] * self.dimension
        # Map distinct semantic concepts onto orthogonal basis slots
        if any(k in lowered for k in ("light", "darkness", "heavens", "created", "creation")):
            vec[0] += 1.0
        if any(k in lowered for k in ("shepherd", "pastures", "waters", "sheep", "flock")):
            vec[1] += 1.0
        if any(k in lowered for k in ("covenant", "promise", "oath")):
            vec[2] += 1.0
        if any(k in lowered for k in ("altunique", "alternate")):
            vec[3] += 1.0
        # Add small deterministic fallback signal so vectors are never zero
        vec[4] = 0.05
        norm = math.sqrt(sum(v * v for v in vec))
        return [v / norm for v in vec]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._encode_one(t) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        return self._encode_one(query)


@pytest.fixture()
def search_db(tmp_path):
    db_file = tmp_path / "m5_search.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _fk(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(engine)
    SessionCls = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with SessionCls() as db:
        ed1 = Edition(
            code="WEB",
            source_id="eng-web",
            name="World English Bible Test",
            language="eng",
            source_name="eBible.org",
            source_url="https://ebible.org",
            source_checksum="chk_web",
            license_type="Public Domain",
            versification="eng",
            imported_at=datetime.now(timezone.utc),
        )
        ed2 = Edition(
            code="ALT",
            source_id="eng-alt",
            name="Alternate Edition",
            language="eng",
            source_name="Test",
            source_url="https://example.org",
            source_checksum="chk_alt",
            license_type="Public Domain",
            versification="eng",
            imported_at=datetime.now(timezone.utc),
        )
        db.add_all([ed1, ed2])
        db.flush()

        gen = Book(edition_id=ed1.id, code="GEN", book_order=1, name="Genesis", section="OT", chapter_count=1, verse_count=3)
        psa = Book(edition_id=ed1.id, code="PSA", book_order=2, name="Psalms", section="OT", chapter_count=1, verse_count=1)
        alt_gen = Book(edition_id=ed2.id, code="GEN", book_order=1, name="Genesis Alt", section="OT", chapter_count=1, verse_count=1)
        db.add_all([gen, psa, alt_gen])
        db.flush()

        g1 = Chapter(edition_id=ed1.id, book_id=gen.id, chapter_number=1, chapter_label="1", verse_count=3)
        p23 = Chapter(edition_id=ed1.id, book_id=psa.id, chapter_number=23, chapter_label="23", verse_count=1)
        ag1 = Chapter(edition_id=ed2.id, book_id=alt_gen.id, chapter_number=1, chapter_label="1", verse_count=1)
        db.add_all([g1, p23, ag1])
        db.flush()

        db.add_all([
            Verse(
                edition_id=ed1.id, book_id=gen.id, chapter_id=g1.id,
                chapter_number=1, verse_number=1, verse_label="1", canonical_order=1,
                text_display="In the beginning, God created the heavens and the earth.",
                text_clean="In the beginning, God created the heavens and the earth.",
                raw_usfm="In the beginning, God created the heavens and the earth.",
            ),
            Verse(
                edition_id=ed1.id, book_id=gen.id, chapter_id=g1.id,
                chapter_number=1, verse_number=3, verse_label="3", canonical_order=2,
                text_display="God said, Let there be light, and there was light.",
                text_clean="God said, Let there be light, and there was light.",
                raw_usfm="God said, Let there be light, and there was light.",
            ),
            Verse(
                edition_id=ed1.id, book_id=gen.id, chapter_id=g1.id,
                chapter_number=1, verse_number=4, verse_label="4", canonical_order=3,
                text_display="",
                text_clean="",
                raw_usfm="",
                metadata_json={"omitted": True},
            ),
            Verse(
                edition_id=ed1.id, book_id=psa.id, chapter_id=p23.id,
                chapter_number=23, verse_number=1, verse_label="1", canonical_order=4,
                text_display="Yahweh is my shepherd; I shall lack nothing.",
                text_clean="Yahweh is my shepherd; I shall lack nothing.",
                raw_usfm="Yahweh is my shepherd; I shall lack nothing.",
            ),
            Verse(
                edition_id=ed2.id, book_id=alt_gen.id, chapter_id=ag1.id,
                chapter_number=1, verse_number=1, verse_label="1", canonical_order=1,
                text_display="Altunique alternate creation light.",
                text_clean="Altunique alternate creation light.",
                raw_usfm="Altunique alternate creation light.",
            ),
        ])
        db.commit()

    yield SessionCls
    engine.dispose()


def test_embedding_batch_idempotency_and_status(search_db):
    embedder = DeterministicMockEmbedder()
    with search_db() as db:
        rep1 = embed_edition_verses(db, edition_code="WEB", embedder=embedder, batch_size=2)
        assert rep1.total_verses == 4
        assert rep1.embeddable_verses == 3
        assert rep1.embedded_new == 3
        assert rep1.skipped_empty == 1
        assert rep1.skipped_existing == 0

        # Re-run must create zero duplicates
        rep2 = embed_edition_verses(db, edition_code="WEB", embedder=embedder, batch_size=2)
        assert rep2.embedded_new == 0
        assert rep2.updated_existing == 0
        assert rep2.skipped_existing == 3
        assert db.scalar(select(func.count(VerseEmbedding.id))) == 3

        status = get_embedding_status(db, edition_code="WEB", model_name=embedder.model_name)
        assert status.embedded_verses == 3
        assert status.embeddable_verses == 3
        assert status.coverage_percent == 100.0

        # Updating verse text triggers clean in-place update without duplicate
        v = db.scalar(select(Verse).where(Verse.text_clean.like("%shepherd%")))
        assert v is not None
        v.text_clean = "Yahweh is my shepherd beside quiet waters."
        db.commit()

        rep3 = embed_edition_verses(db, edition_code="WEB", embedder=embedder, batch_size=2)
        assert rep3.embedded_new == 0
        assert rep3.updated_existing == 1
        assert rep3.skipped_existing == 2
        assert db.scalar(select(func.count(VerseEmbedding.id))) == 3


def test_retrieval_semantic_lexical_hybrid_and_edition_isolation(search_db):
    embedder = DeterministicMockEmbedder()
    with search_db() as db:
        embed_edition_verses(db, edition_code="WEB", embedder=embedder)
        embed_edition_verses(db, edition_code="ALT", embedder=embedder)

        # Semantic query for sheep/flock retrieves Psalm 23 via vector similarity even without exact token
        sem_hits = retrieve_passages(
            db,
            query="flock and pastures",
            edition_code="WEB",
            mode="semantic",
            limit=3,
            embedder=embedder,
            min_semantic_score=0.5,
        )
        assert len(sem_hits) == 1
        assert sem_hits[0].book_code == "PSA"
        assert sem_hits[0].edition_code == "WEB"
        assert sem_hits[0].match_type == "semantic"

        # Hybrid search ranks "light" and "created" in Genesis and excludes ALT edition
        hyb_hits = retrieve_passages(
            db,
            query="light created",
            edition_code="WEB",
            mode="hybrid",
            limit=5,
            embedder=embedder,
        )
        assert len(hyb_hits) >= 2
        assert all(p.edition_code == "WEB" for p in hyb_hits)
        assert all("Altunique" not in p.text_clean for p in hyb_hits)
        assert any(p.match_type == "hybrid" for p in hyb_hits)

        # Book-scoped filter
        psa_only = retrieve_passages(
            db,
            query="shepherd",
            edition_code="WEB",
            book_code="PSA",
            mode="hybrid",
            limit=5,
            embedder=embedder,
        )
        assert len(psa_only) == 1
        assert psa_only[0].chapter_number == 23

        # Explicit scripture reference detection resolves Genesis 1:1-3 directly
        ref_hits = retrieve_passages(
            db,
            query="What does Genesis 1:1-3 say?",
            edition_code="WEB",
            mode="hybrid",
            limit=5,
            embedder=embedder,
        )
        assert [p.verse_label for p in ref_hits[:2]] == ["1", "3"]
        assert all(p.match_type == "reference" for p in ref_hits[:2])

        # Casual/non-matching terms produce no lexical hits
        no_lex = retrieve_passages(
            db,
            query="quantum computing python",
            edition_code="WEB",
            mode="lexical",
            limit=5,
            embedder=embedder,
        )
        assert no_lex == []
