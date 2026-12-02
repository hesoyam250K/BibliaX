from pathlib import Path

from app.ingestion.usfm_parser import parse_usfm_file, parse_verse_number
from app.ingestion.importer import parse_usfm_directory


ROOT_DIR = Path(__file__).resolve().parents[2]
WEB_USFM_DIR = ROOT_DIR / "data" / "raw" / "WEB" / "extracted"


def test_parse_verse_number_variants():
    assert parse_verse_number("1") == 1
    assert parse_verse_number("15-16") == 15
    assert parse_verse_number("12a") == 12
    assert parse_verse_number("abc") is None


def test_usfm_parser_preserves_display_clean_and_metadata(tmp_path: Path):
    sample = tmp_path / "02-PSA-sample.usfm"
    sample.write_text(
        "\n".join(
            [
                r"\id PSA Sample WEB",
                r"\h Psalms",
                r"\toc1 The Book of Psalms",
                r"\toc2 Psalms",
                r"\toc3 Psa",
                r"\c 3",
                r"\d A Psalm by David.",
                r"\q1",
                r'\v 1 \w Yahweh|strong="H3068"\w*, how\f + \fr 3:1 \ft Note \+wh word\+wh*.\f*',
                r'\q2 \wj \+w blessed|strong="H0835"\+w*!\wj*\x + \xo 3:1 \xt Gen 1:1\x*',
                r"\v 2-3 Combined verse text.",
            ]
        ),
        encoding="utf-8",
    )

    book = parse_usfm_file(sample)
    assert book.code == "PSA"
    assert book.section == "OT"
    assert book.is_scripture is True
    assert not book.issues
    assert len(book.chapters) == 1

    chap = book.chapters[0]
    assert chap.chapter_number == 3
    assert chap.superscription == "A Psalm by David."
    assert len(chap.verses) == 2

    v1 = chap.verses[0]
    assert v1.verse_label == "1"
    assert v1.verse_number == 1
    assert v1.text_display == "Yahweh, how\nblessed!"
    assert v1.text_clean == "Yahweh, how blessed!"
    assert v1.strongs_count == 2
    assert len(v1.footnotes) == 1
    assert len(v1.cross_references) == 1

    v2 = chap.verses[1]
    assert v2.verse_label == "2-3"
    assert v2.verse_number == 2
    assert v2.text_clean == "Combined verse text."


def test_usfm_parser_detects_malformed_and_duplicate_references(tmp_path: Path):
    bad = tmp_path / "99-BAD.usfm"
    bad.write_text(
        "\n".join(
            [
                r"\id GEN Bad Sample",
                r"\v 1 Verse before chapter",
                r"\c X",
                r"\c 1",
                r"\v abc Non-numeric verse",
                r"\v 1 First verse",
                r"\v 1 Duplicate verse",
                r"\v 2 ",
            ]
        ),
        encoding="utf-8",
    )

    book = parse_usfm_file(bad)
    messages = [issue.message for issue in book.issues]
    assert any("before any chapter" in m for m in messages)
    assert any("Malformed chapter number" in m for m in messages)
    assert any("Malformed verse reference" in m for m in messages)
    assert any("Duplicate verse reference 1:1" in m for m in messages)
    assert any("Empty clean text at GEN 1:2" in m for m in messages)


def test_real_web_usfm_corpus_parsing_integrity():
    assert WEB_USFM_DIR.is_dir(), f"Missing WEB USFM directory: {WEB_USFM_DIR}"
    books, skipped, global_issues = parse_usfm_directory(WEB_USFM_DIR)

    assert len(books) == 81
    assert len(skipped) == 2
    all_issues = list(global_issues)
    for b in books:
        all_issues.extend(b.issues)
    assert all_issues == []

    # Verify ordering and expected totals
    assert books[0].code == "GEN"
    assert books[-1].code == "REV"
    assert sum(len(b.chapters) for b in books) == 1402
    assert sum(len(c.verses) for b in books for c in b.chapters) == 38058
    assert all(
        "strong=" not in v.text_clean and "|" not in v.text_clean
        for b in books
        for c in b.chapters
        for v in c.verses
    )

    # Verify Psalm 151 published chapter label (\cp 151) & Sirach range label preserved
    ps2 = next(b for b in books if b.code == "PS2")
    assert ps2.chapters[0].chapter_number == 1
    assert ps2.chapters[0].chapter_label == "151"

    sir = next(b for b in books if b.code == "SIR")
    sir_11_labels = [v.verse_label for v in sir.chapters[10].verses]
    assert "15-16" in sir_11_labels
