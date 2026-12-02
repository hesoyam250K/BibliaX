from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.models import Book, Chapter, Edition, Verse
from app.ingestion.importer import import_usfm_edition
from app.ingestion.web_metadata import WEB_EDITION_SPEC


ROOT_DIR = Path(__file__).resolve().parents[2]
WEB_USFM_DIR = ROOT_DIR / "data" / "raw" / "WEB" / "extracted"
WEB_ARCHIVE = ROOT_DIR / "data" / "raw" / "WEB" / "eng-web_usfm.zip"


@contextmanager
def _make_sqlite_session(db_path: Path):
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _set_fk_pragma(dbapi_conn, _connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    SessionCls = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    session = SessionCls()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_import_web_dataset_and_repeatability(tmp_path: Path):
    db_file = tmp_path / "test_bibliax.db"
    with _make_sqlite_session(db_file) as db:
        report1 = import_usfm_edition(
            db=db,
            usfm_dir=WEB_USFM_DIR,
            edition_spec=WEB_EDITION_SPEC,
            archive_path=WEB_ARCHIVE if WEB_ARCHIVE.is_file() else None,
        )
        assert report1.status == "imported"
        assert report1.errors == []
        assert report1.warnings == []
        assert report1.books_imported == 81
        assert report1.chapters_imported == 1402
        assert report1.verses_imported == 38058

        # Metadata & licensing verification
        edition = db.scalar(select(Edition).where(Edition.code == "WEB"))
        assert edition is not None
        assert edition.name == "World English Bible Classic"
        assert edition.license_type == "Public Domain"
        assert "eBible.org" in edition.source_name
        assert len(edition.source_checksum) == 64

        # Ordering & linkage verification
        book_orders = db.scalars(
            select(Book.book_order).where(Book.edition_id == edition.id).order_by(Book.book_order)
        ).all()
        assert book_orders == list(range(1, 82))

        gen1_v1 = db.scalar(
            select(Verse)
            .join(Book, Verse.book_id == Book.id)
            .where(Book.code == "GEN", Verse.chapter_number == 1, Verse.verse_number == 1)
        )
        assert gen1_v1 is not None
        assert gen1_v1.edition_id == edition.id
        assert gen1_v1.text_clean == "In the beginning, God created the heavens and the earth."
        assert gen1_v1.canonical_order == 1

        # Repeatability without duplicates
        report2 = import_usfm_edition(
            db=db,
            usfm_dir=WEB_USFM_DIR,
            edition_spec=WEB_EDITION_SPEC,
            archive_path=WEB_ARCHIVE if WEB_ARCHIVE.is_file() else None,
        )
        assert report2.status == "already_imported"
        assert db.scalar(select(func.count(Edition.id))) == 1
        assert db.scalar(select(func.count(Book.id))) == 81
        assert db.scalar(select(func.count(Chapter.id))) == 1402
        assert db.scalar(select(func.count(Verse.id))) == 38058

        # Replace mode refreshes cleanly without duplicates
        report3 = import_usfm_edition(
            db=db,
            usfm_dir=WEB_USFM_DIR,
            edition_spec=WEB_EDITION_SPEC,
            archive_path=WEB_ARCHIVE if WEB_ARCHIVE.is_file() else None,
            replace=True,
        )
        assert report3.status == "replaced"
        assert db.scalar(select(func.count(Edition.id))) == 1
        assert db.scalar(select(func.count(Verse.id))) == 38058


def test_import_aborts_on_malformed_usfm(tmp_path: Path):
    bad_dir = tmp_path / "bad_usfm"
    bad_dir.mkdir()
    (bad_dir / "02-GEN.usfm").write_text(
        "\\id GEN Bad\n\\c 1\n\\v 1 Good\n\\v 1 Duplicate\n", encoding="utf-8"
    )

    db_file = tmp_path / "bad_import.db"
    with _make_sqlite_session(db_file) as db:
        report = import_usfm_edition(db=db, usfm_dir=bad_dir, edition_spec=WEB_EDITION_SPEC)
        assert report.status == "failed"
        assert len(report.errors) >= 1
        assert db.scalar(select(func.count(Edition.id))) == 0
        assert db.scalar(select(func.count(Verse.id))) == 0
