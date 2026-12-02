"""API and database integration tests for M3 analytics endpoints."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.analytics.service import clear_analytics_cache, get_word_frequencies
from app.db.base import Base
from app.db.models import Book, Chapter, Edition, Verse
from app.db.session import get_db
from app.main import create_app


@pytest.fixture(scope="module")
def analytics_env(tmp_path_factory: pytest.TempPathFactory):
    db_dir = tmp_path_factory.mktemp("analytics_db")
    db_file = db_dir / "analytics_test.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _set_fk_pragma(dbapi_conn, _connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with TestingSession() as db:
        # Primary edition ED1
        ed1 = Edition(
            code="WEB",
            source_id="eng-web",
            name="World English Bible Test",
            language="eng",
            dialect="American",
            source_name="eBible.org",
            source_url="https://ebible.org",
            source_checksum="checksum_web_test",
            license_type="Public Domain",
            versification="eng",
            imported_at=datetime.now(timezone.utc),
        )
        # Secondary edition ED2 for strict edition isolation checks
        ed2 = Edition(
            code="ALT",
            source_id="eng-alt",
            name="Alternate Edition Test",
            language="eng",
            dialect="American",
            source_name="Test",
            source_url="https://example.org",
            source_checksum="checksum_alt_test",
            license_type="Public Domain",
            versification="eng",
            imported_at=datetime.now(timezone.utc),
        )
        db.add_all([ed1, ed2])
        db.flush()

        gen = Book(
            edition_id=ed1.id, code="GEN", book_order=1, name="Genesis", section="OT",
            chapter_count=2, verse_count=3,
        )
        jhn = Book(
            edition_id=ed1.id, code="JHN", book_order=2, name="John", section="NT",
            chapter_count=1, verse_count=2,
        )
        alt_gen = Book(
            edition_id=ed2.id, code="GEN", book_order=1, name="Genesis Alt", section="OT",
            chapter_count=1, verse_count=1,
        )
        db.add_all([gen, jhn, alt_gen])
        db.flush()

        g1 = Chapter(edition_id=ed1.id, book_id=gen.id, chapter_number=1, chapter_label="1", verse_count=2)
        g2 = Chapter(edition_id=ed1.id, book_id=gen.id, chapter_number=2, chapter_label="2", verse_count=1)
        j1 = Chapter(edition_id=ed1.id, book_id=jhn.id, chapter_number=1, chapter_label="1", verse_count=2)
        a1 = Chapter(edition_id=ed2.id, book_id=alt_gen.id, chapter_number=1, chapter_label="1", verse_count=1)
        db.add_all([g1, g2, j1, a1])
        db.flush()

        db.add_all([
            Verse(
                edition_id=ed1.id, book_id=gen.id, chapter_id=g1.id,
                chapter_number=1, verse_number=1, verse_label="1", canonical_order=1,
                text_display="In the beginning, God created light.",
                text_clean="In the beginning, God created light.",
                raw_usfm="In the beginning, God created light.",
            ),
            Verse(
                edition_id=ed1.id, book_id=gen.id, chapter_id=g1.id,
                chapter_number=1, verse_number=2, verse_label="2", canonical_order=2,
                text_display="God saw light, and light was good.",
                text_clean="God saw light, and light was good.",
                raw_usfm="God saw light, and light was good.",
            ),
            Verse(
                edition_id=ed1.id, book_id=gen.id, chapter_id=g2.id,
                chapter_number=2, verse_number=1, verse_label="1", canonical_order=3,
                text_display="Lawful covenant and covenant peace.",
                text_clean="Lawful covenant and covenant peace.",
                raw_usfm="Lawful covenant and covenant peace.",
            ),
            Verse(
                edition_id=ed1.id, book_id=jhn.id, chapter_id=j1.id,
                chapter_number=1, verse_number=1, verse_label="1", canonical_order=4,
                text_display="In the beginning was the Word, and God’s light.",
                text_clean="In the beginning was the Word, and God’s light.",
                raw_usfm="In the beginning was the Word, and God’s light.",
            ),
            Verse(
                edition_id=ed1.id, book_id=jhn.id, chapter_id=j1.id,
                chapter_number=1, verse_number=2, verse_label="2", canonical_order=5,
                text_display="The light shines.",
                text_clean="The light shines.",
                raw_usfm="The light shines.",
            ),
            Verse(
                edition_id=ed2.id, book_id=alt_gen.id, chapter_id=a1.id,
                chapter_number=1, verse_number=1, verse_label="1", canonical_order=1,
                text_display="Zetaunique altword only in ALT.",
                text_clean="Zetaunique altword only in ALT.",
                raw_usfm="Zetaunique altword only in ALT.",
            ),
        ])
        db.commit()

    clear_analytics_cache()
    app = create_app()

    def override_get_db():
        with TestingSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, TestingSession
    app.dependency_overrides.clear()
    clear_analytics_cache()
    engine.dispose()


def test_overview_and_edition_isolation(analytics_env):
    client, _ = analytics_env

    web_res = client.get("/api/v1/analytics/overview?edition=WEB&top_n=5")
    assert web_res.status_code == 200
    web = web_res.json()
    assert web["edition_code"] == "WEB"
    assert web["book_count"] == 2
    assert web["chapter_count"] == 3
    assert web["verse_count"] == 5
    assert web["section_book_counts"] == {"OT": 1, "NT": 1}
    assert web["top_words"][0]["word"] == "light"
    assert web["top_words"][0]["count"] == 5

    # Ensure ALT edition is completely isolated
    alt_res = client.get("/api/v1/analytics/overview?edition=ALT")
    assert alt_res.status_code == 200
    alt = alt_res.json()
    assert alt["book_count"] == 1
    assert alt["verse_count"] == 1
    assert alt["total_words"] == 5
    assert all(item["word"] != "zetaunique" for item in web["top_words"])


def test_words_api_matches_service_and_handles_filters(analytics_env):
    client, TestingSession = analytics_env

    resp = client.get(
        "/api/v1/analytics/words?edition=WEB&book_code=GEN&exclude_stopwords=true&order=most"
    )
    assert resp.status_code == 200
    body = resp.json()

    with TestingSession() as db:
        _, _, direct = get_word_frequencies(
            db, edition_code="WEB", book_code="GEN", exclude_stopwords=True, order="most"
        )
    assert body["total_tokens"] == direct.total_tokens
    assert body["unique_tokens"] == direct.unique_tokens
    assert [(i["word"], i["count"]) for i in body["items"]] == [
        (w.word, w.count) for w in direct.items
    ]

    # Empty result when min_frequency exceeds maximum count
    empty_resp = client.get("/api/v1/analytics/words?edition=WEB&min_frequency=999")
    assert empty_resp.status_code == 200
    assert empty_resp.json()["items"] == []
    assert empty_resp.json()["total"] == 0


def test_vocabulary_books_chapters_and_compare_endpoints(analytics_env):
    client, _ = analytics_env

    vocab = client.get("/api/v1/analytics/vocabulary?edition=WEB&book_code=GEN&chapter=1")
    assert vocab.status_code == 200
    v_data = vocab.json()
    assert v_data["total_words"] == 13
    assert v_data["unique_words"] == 10

    books = client.get("/api/v1/analytics/books?edition=WEB")
    assert books.status_code == 200
    b_data = books.json()
    assert b_data["total"] == 2
    assert [b["book_code"] for b in b_data["items"]] == ["GEN", "JHN"]

    chapters = client.get("/api/v1/analytics/chapters?edition=WEB&book_code=GEN")
    assert chapters.status_code == 200
    c_data = chapters.json()
    assert c_data["total"] == 2
    assert [c["chapter_number"] for c in c_data["items"]] == [1, 2]

    cmp_res = client.get("/api/v1/analytics/books/compare?edition=WEB&books=GEN,JHN&exclude_stopwords=true")
    assert cmp_res.status_code == 200
    cmp_data = cmp_res.json()
    assert [b["book_code"] for b in cmp_data["books"]] == ["GEN", "JHN"]
    assert cmp_data["pairwise_overlaps"][0]["shared_unique_words"] >= 2  # beginning, light


def test_phrases_endpoint_and_invalid_filters(analytics_env):
    client, _ = analytics_env

    # Word-boundary phrase match inside WEB only
    p1 = client.get("/api/v1/analytics/phrases?edition=WEB&q=in+the+beginning")
    assert p1.status_code == 200
    p1_data = p1.json()
    assert p1_data["total_occurrences"] == 2
    assert p1_data["matching_verses_count"] == 2

    # Ensure 'zetaunique' in ALT does not leak into WEB phrase search
    p_iso = client.get("/api/v1/analytics/phrases?edition=WEB&q=zetaunique")
    assert p_iso.status_code == 200
    assert p_iso.json()["total_occurrences"] == 0

    # Validation / error responses
    assert client.get("/api/v1/analytics/words?chapter=1").status_code == 422
    assert client.get("/api/v1/analytics/books/compare?books=GEN").status_code == 422
    assert client.get("/api/v1/analytics/phrases?q=!!!").status_code == 422
    assert client.get("/api/v1/analytics/overview?edition=MISSING").status_code == 404
    assert client.get("/api/v1/analytics/vocabulary?edition=WEB&book_code=XYZ").status_code == 404
    assert client.get("/api/v1/analytics/words?edition=WEB&book_code=GEN&chapter=99").status_code == 404
