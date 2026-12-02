from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import time
from typing import Any

from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session

from app.db.models import Book, Chapter, Edition, Verse
from app.ingestion.usfm_parser import ParseIssue, ParsedBook, parse_usfm_file
from app.ingestion.web_metadata import EditionSpec, WEB_EDITION_SPEC


@dataclass
class ImportReport:
    """Structured summary produced by a USFM dataset import run."""

    edition_code: str
    status: str  # "imported" | "already_imported" | "replaced" | "failed"
    source_dir: str
    source_checksum: str
    files_scanned: int = 0
    books_imported: int = 0
    books_skipped: list[str] = field(default_factory=list)
    chapters_imported: int = 0
    verses_imported: int = 0
    omitted_verses: int = 0
    footnotes_extracted: int = 0
    cross_references_extracted: int = 0
    warnings: list[dict[str, Any]] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)
    duration_seconds: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compute_source_checksum(usfm_dir: Path, archive_path: Path | None = None) -> str:
    """Compute SHA-256 checksum of the source archive or sorted USFM files."""
    if archive_path is not None and archive_path.is_file():
        h = hashlib.sha256()
        with archive_path.open("rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    h = hashlib.sha256()
    for file_path in sorted(usfm_dir.glob("*.usfm")):
        h.update(file_path.name.encode("utf-8"))
        h.update(file_path.read_bytes())
    return h.hexdigest()


def _usfm_sort_key(path: Path) -> tuple[int, str]:
    stem_prefix = path.name.split("-", 1)[0]
    if stem_prefix.isdigit():
        return (int(stem_prefix), path.name)
    return (999999, path.name)


def parse_usfm_directory(usfm_dir: Path) -> tuple[list[ParsedBook], list[str], list[ParseIssue]]:
    """Parse all *.usfm files in a directory and validate cross-book consistency."""
    files = sorted(usfm_dir.glob("*.usfm"), key=_usfm_sort_key)
    parsed_books: list[ParsedBook] = []
    skipped_books: list[str] = []
    global_issues: list[ParseIssue] = []
    seen_book_codes: set[str] = set()

    for file_path in files:
        parsed = parse_usfm_file(file_path)
        if not parsed.is_scripture:
            skipped_books.append(f"{parsed.code or file_path.name} ({file_path.name})")
            continue

        if parsed.code in seen_book_codes:
            global_issues.append(
                ParseIssue(
                    severity="error",
                    file_name=file_path.name,
                    line_number=1,
                    message=f"Duplicate book code '{parsed.code}' across USFM files",
                )
            )
            continue
        seen_book_codes.add(parsed.code)

        # Validate chapter ordering and non-empty chapters
        expected_chapter = 1
        for chap in parsed.chapters:
            if chap.chapter_number != expected_chapter:
                global_issues.append(
                    ParseIssue(
                        severity="warning",
                        file_name=file_path.name,
                        line_number=1,
                        message=(
                            f"Non-sequential chapter {chap.chapter_number} "
                            f"(expected {expected_chapter}) in {parsed.code}"
                        ),
                    )
                )
            expected_chapter = chap.chapter_number + 1
            if not chap.verses:
                global_issues.append(
                    ParseIssue(
                        severity="warning",
                        file_name=file_path.name,
                        line_number=1,
                        message=f"Chapter {parsed.code} {chap.chapter_number} contains zero verses",
                    )
                )

        if not parsed.chapters:
            global_issues.append(
                ParseIssue(
                    severity="error",
                    file_name=file_path.name,
                    line_number=1,
                    message=f"Scripture file {file_path.name} ({parsed.code}) contains zero chapters",
                )
            )

        parsed_books.append(parsed)

    return parsed_books, skipped_books, global_issues


def import_usfm_edition(
    db: Session,
    usfm_dir: Path,
    edition_spec: EditionSpec = WEB_EDITION_SPEC,
    archive_path: Path | None = None,
    replace: bool = False,
) -> ImportReport:
    """
    Parse and idempotently import a USFM Bible edition into the database.

    Re-running with the same edition code and source checksum without replace=True
    preserves existing records and produces zero duplicates.
    """
    started = time.perf_counter()
    usfm_files = sorted(usfm_dir.glob("*.usfm"), key=_usfm_sort_key)
    checksum = compute_source_checksum(usfm_dir, archive_path=archive_path)

    report = ImportReport(
        edition_code=edition_spec.code,
        status="failed",
        source_dir=str(usfm_dir),
        source_checksum=checksum,
        files_scanned=len(usfm_files),
    )

    if not usfm_files:
        report.errors.append(
            {"file": str(usfm_dir), "line": 0, "message": "No *.usfm files found in source directory"}
        )
        report.duration_seconds = round(time.perf_counter() - started, 3)
        return report

    existing = db.scalar(select(Edition).where(Edition.code == edition_spec.code))
    if existing is not None and not replace and existing.source_checksum == checksum:
        report.status = "already_imported"
        report.books_imported = db.scalar(
            select(func.count(Book.id)).where(Book.edition_id == existing.id)
        ) or 0
        report.chapters_imported = db.scalar(
            select(func.count(Chapter.id)).where(Chapter.edition_id == existing.id)
        ) or 0
        report.verses_imported = db.scalar(
            select(func.count(Verse.id)).where(Verse.edition_id == existing.id)
        ) or 0
        report.duration_seconds = round(time.perf_counter() - started, 3)
        return report

    parsed_books, skipped_books, global_issues = parse_usfm_directory(usfm_dir)
    report.books_skipped = skipped_books

    all_issues = list(global_issues)
    for book in parsed_books:
        all_issues.extend(book.issues)

    for issue in all_issues:
        payload = {
            "file": issue.file_name,
            "line": issue.line_number,
            "message": issue.message,
        }
        if issue.severity == "error":
            report.errors.append(payload)
        else:
            report.warnings.append(payload)

    if report.errors:
        report.status = "failed"
        report.duration_seconds = round(time.perf_counter() - started, 3)
        return report

    was_replaced = False
    if existing is not None:
        db.execute(delete(Edition).where(Edition.id == existing.id))
        db.flush()
        was_replaced = True

    edition = Edition(
        code=edition_spec.code,
        source_id=edition_spec.source_id,
        name=edition_spec.name,
        language=edition_spec.language,
        dialect=edition_spec.dialect,
        source_name=edition_spec.source_name,
        source_url=edition_spec.source_url,
        source_checksum=checksum,
        license_type=edition_spec.license_type,
        license_notes=edition_spec.license_notes,
        versification=edition_spec.versification,
        imported_at=datetime.now(timezone.utc),
        metadata_json={
            "format": "USFM",
            "books_skipped": skipped_books,
            "files_scanned": len(usfm_files),
        },
    )
    db.add(edition)
    db.flush()

    canonical_order = 0
    for book_idx, parsed_book in enumerate(parsed_books, start=1):
        book_verse_total = sum(len(ch.verses) for ch in parsed_book.chapters)
        book_model = Book(
            edition_id=edition.id,
            code=parsed_book.code,
            book_order=book_idx,
            file_prefix=parsed_book.file_prefix,
            name=parsed_book.name,
            long_name=parsed_book.long_name,
            short_name=parsed_book.short_name,
            section=parsed_book.section or "OTHER",
            chapter_count=len(parsed_book.chapters),
            verse_count=book_verse_total,
        )
        db.add(book_model)
        db.flush()

        report.books_imported += 1
        for parsed_chap in parsed_book.chapters:
            chap_model = Chapter(
                edition_id=edition.id,
                book_id=book_model.id,
                chapter_number=parsed_chap.chapter_number,
                chapter_label=parsed_chap.chapter_label,
                superscription=parsed_chap.superscription,
                verse_count=len(parsed_chap.verses),
            )
            db.add(chap_model)
            db.flush()
            report.chapters_imported += 1

            verse_rows: list[dict[str, Any]] = []
            for parsed_verse in parsed_chap.verses:
                canonical_order += 1
                if parsed_verse.is_omitted:
                    report.omitted_verses += 1
                report.footnotes_extracted += len(parsed_verse.footnotes)
                report.cross_references_extracted += len(parsed_verse.cross_references)

                verse_meta: dict[str, Any] = {}
                if parsed_verse.footnotes:
                    verse_meta["footnotes"] = parsed_verse.footnotes
                if parsed_verse.cross_references:
                    verse_meta["cross_references"] = parsed_verse.cross_references
                if parsed_verse.strongs_count:
                    verse_meta["strongs_count"] = parsed_verse.strongs_count
                if parsed_verse.is_omitted:
                    verse_meta["omitted"] = True

                verse_rows.append(
                    {
                        "edition_id": edition.id,
                        "book_id": book_model.id,
                        "chapter_id": chap_model.id,
                        "chapter_number": parsed_verse.chapter_number,
                        "verse_number": parsed_verse.verse_number,
                        "verse_label": parsed_verse.verse_label,
                        "canonical_order": canonical_order,
                        "text_display": parsed_verse.text_display,
                        "text_clean": parsed_verse.text_clean,
                        "raw_usfm": parsed_verse.raw_usfm,
                        "metadata_json": verse_meta or None,
                    }
                )
            if verse_rows:
                db.execute(insert(Verse), verse_rows)
            report.verses_imported += len(verse_rows)

    db.commit()
    report.status = "replaced" if was_replaced else "imported"
    report.duration_seconds = round(time.perf_counter() - started, 3)
    return report
