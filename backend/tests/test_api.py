from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.session import get_db
from app.ingestion.importer import import_usfm_edition
from app.ingestion.web_metadata import WEB_EDITION_SPEC
from app.main import create_app


@pytest.fixture(scope="module")
def api_client(tmp_path_factory: pytest.TempPathFactory):
    db_dir = tmp_path_factory.mktemp("api_db")
    db_file = db_dir / "api_test.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _set_fk_pragma(dbapi_conn, _connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    # Seed mini valid USFM fixture covering OT + NT + Psalm superscription
    usfm_dir = db_dir / "usfm"
    usfm_dir.mkdir()
    (usfm_dir / "02-GEN.usfm").write_text(
        "\n".join(
            [
                r"\id GEN Test WEB",
                r"\h Genesis",
                r"\toc1 The First Book of Moses, Genesis",
                r"\toc2 Genesis",
                r"\toc3 Gen",
                r"\c 1",
                r"\v 1 In the beginning, God created the heavens and the earth.",
                r"\v 2 The earth was formless and empty.",
            ]
        ),
        encoding="utf-8",
    )
    (usfm_dir / "20-PSA.usfm").write_text(
        "\n".join(
            [
                r"\id PSA Test WEB",
                r"\h Psalms",
                r"\toc2 Psalms",
                r"\toc3 Psa",
                r"\c 3",
                r"\d A Psalm by David.",
                r"\v 1 Yahweh, how my adversaries have increased!",
            ]
        ),
        encoding="utf-8",
    )
    (usfm_dir / "70-MAT.usfm").write_text(
        "\n".join(
            [
                r"\id MAT Test WEB",
                r"\h Matthew",
                r"\toc2 Matthew",
                r"\toc3 Mat",
                r"\c 1",
                r"\v 1 The book of the genealogy of Jesus Christ.",
            ]
        ),
        encoding="utf-8",
    )

    with TestingSession() as db:
        report = import_usfm_edition(db=db, usfm_dir=usfm_dir, edition_spec=WEB_EDITION_SPEC)
        assert report.status == "imported"

    app = create_app()

    def override_get_db():
        with TestingSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    engine.dispose()


def test_health_and_editions_endpoints(api_client: TestClient):
    health = api_client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "database": "ok", "edition_count": 1, "detail": None}

    editions = api_client.get("/api/v1/editions")
    assert editions.status_code == 200
    data = editions.json()
    assert data["total"] == 1
    assert data["items"][0]["code"] == "WEB"
    assert data["items"][0]["license_type"] == "Public Domain"
    assert data["items"][0]["book_count"] == 3
    assert data["items"][0]["verse_count"] == 4


def test_books_endpoints_and_pagination(api_client: TestClient):
    resp = api_client.get("/api/v1/books?edition=WEB&limit=2&offset=0")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 3
    assert len(body["items"]) == 2
    assert [b["code"] for b in body["items"]] == ["GEN", "PSA"]

    nt_resp = api_client.get("/api/v1/books?section=NT")
    assert nt_resp.status_code == 200
    assert [b["code"] for b in nt_resp.json()["items"]] == ["MAT"]

    psa_id = body["items"][1]["id"]
    detail = api_client.get(f"/api/v1/books/{psa_id}")
    assert detail.status_code == 200
    detail_json = detail.json()
    assert detail_json["code"] == "PSA"
    assert detail_json["chapters"][0]["superscription"] == "A Psalm by David."

    missing = api_client.get("/api/v1/books/99999")
    assert missing.status_code == 404


def test_verses_endpoint_filters_and_validation(api_client: TestClient):
    bad = api_client.get("/api/v1/verses?chapter=1")
    assert bad.status_code == 422

    gen = api_client.get("/api/v1/verses?edition=WEB&book_code=GEN&chapter=1")
    assert gen.status_code == 200
    payload = gen.json()
    assert payload["total"] == 2
    assert payload["items"][0]["verse_label"] == "1"
    assert payload["items"][0]["text_clean"].startswith("In the beginning")

    search = api_client.get("/api/v1/verses?q=genealogy")
    assert search.status_code == 200
    assert search.json()["total"] == 1
    assert search.json()["items"][0]["book_code"] == "MAT"
