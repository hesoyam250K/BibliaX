from dataclasses import dataclass, field
from pathlib import Path
import re

from app.ingestion.web_metadata import NON_SCRIPTURE_BOOK_CODES, classify_book_section


_LINE_MARKER_RE = re.compile(r"^\\([a-zA-Z0-9]+)(?:\s+(.*))?$")
_VERSE_RE = re.compile(r"^\\v\s+(\S+)(?:\s+(.*))?$")
_CHAPTER_RE = re.compile(r"^\\c\s+(\S+)(?:\s+(.*))?$")

_FOOTNOTE_RE = re.compile(r"\\fe?\s+.*?\\fe?\*", re.DOTALL)
_XREF_RE = re.compile(r"\\x\s+.*?\\x\*", re.DOTALL)
_WORD_ATTR_RE = re.compile(r"\\\+?w\s+([^|\\]*)\|[^\\]*\\\+?w\*")
_WORD_PLAIN_RE = re.compile(r"\\\+?w\s+([^\\]*)\\\+?w\*")
_INLINE_WRAPPER_RE = re.compile(r"\\\+?[a-zA-Z0-9]+\*?")

_PARAGRAPH_BREAK_MARKERS = frozenset(
    {"p", "m", "b", "q", "q1", "q2", "q3", "q4", "pi", "pi1", "pi2", "li", "li1", "li2", "ili", "mi", "nb", "pc"}
)
_BOUNDARY_HEADING_MARKERS = frozenset(
    {"s", "s1", "s2", "s3", "ms", "ms1", "ms2", "sp", "cl", "is", "is1", "is2", "ip", "mt", "mt1", "mt2", "mt3", "r"}
)
_HEADER_MARKERS = frozenset({"id", "ide", "h", "toc1", "toc2", "toc3", "sts", "rem"})


@dataclass
class ParseIssue:
    """Validation warning or error detected during USFM parsing."""

    severity: str  # "warning" | "error"
    file_name: str
    line_number: int
    message: str


@dataclass
class ParsedVerse:
    """Parsed verse record before database insertion."""

    chapter_number: int
    verse_number: int
    verse_label: str
    text_display: str
    text_clean: str
    raw_usfm: str
    footnotes: list[str] = field(default_factory=list)
    cross_references: list[str] = field(default_factory=list)
    strongs_count: int = 0
    is_omitted: bool = False


@dataclass
class ParsedChapter:
    """Parsed chapter record containing ordered verses."""

    chapter_number: int
    chapter_label: str
    superscription: str | None = None
    verses: list[ParsedVerse] = field(default_factory=list)


@dataclass
class ParsedBook:
    """Parsed USFM book result with explicit validation issues."""

    file_name: str
    file_prefix: str | None
    code: str
    name: str
    long_name: str | None
    short_name: str | None
    section: str | None
    is_scripture: bool
    chapters: list[ParsedChapter] = field(default_factory=list)
    issues: list[ParseIssue] = field(default_factory=list)


def parse_verse_number(verse_label: str) -> int | None:
    """Extract the leading integer verse number from labels like '1', '12a', or '15-16'."""
    match = re.match(r"^(\d+)", verse_label.strip())
    if not match:
        return None
    return int(match.group(1))


def _clean_inline_usfm(raw_text: str) -> tuple[str, str, list[str], list[str], int]:
    """
    Separate verse text from footnotes, cross-references, and inline USFM attributes.

    Returns (text_display, text_clean, footnotes, cross_references, strongs_count).
    """
    footnotes = [m.group(0).strip() for m in _FOOTNOTE_RE.finditer(raw_text)]
    cross_refs = [m.group(0).strip() for m in _XREF_RE.finditer(raw_text)]

    stripped = _FOOTNOTE_RE.sub("", raw_text)
    stripped = _XREF_RE.sub("", stripped)

    strongs_count = len(re.findall(r'\|[^\\]*strong="[^"]+"', stripped))
    stripped = _WORD_ATTR_RE.sub(r"\1", stripped)
    stripped = _WORD_PLAIN_RE.sub(r"\1", stripped)
    stripped = _INLINE_WRAPPER_RE.sub("", stripped)

    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in stripped.splitlines()]
    non_empty_lines = [line for line in lines if line]
    text_display = "\n".join(non_empty_lines)
    text_clean = re.sub(r"\s+", " ", " ".join(non_empty_lines)).strip()
    return text_display, text_clean, footnotes, cross_refs, strongs_count


def _extract_file_prefix(file_name: str) -> str | None:
    match = re.match(r"^(\d+)-", file_name)
    return match.group(1) if match else None


def parse_usfm_file(path: Path) -> ParsedBook:
    """Parse a single USFM file into a structured ParsedBook with validation issues."""
    file_name = path.name
    content = path.read_text(encoding="utf-8-sig")
    lines = content.splitlines()

    book_code = ""
    header_h: str | None = None
    toc1: str | None = None
    toc2: str | None = None
    toc3: str | None = None
    mt1: str | None = None

    chapters: list[ParsedChapter] = []
    issues: list[ParseIssue] = []

    current_chapter: ParsedChapter | None = None
    seen_chapters: set[int] = set()
    seen_verses_in_chapter: set[str] = set()

    active_verse_label: str | None = None
    active_verse_num: int | None = None
    active_verse_lines: list[str] = []
    active_verse_start_line: int = 0

    def flush_verse() -> None:
        nonlocal active_verse_label, active_verse_num, active_verse_lines, active_verse_start_line
        if active_verse_label is None or active_verse_num is None or current_chapter is None:
            active_verse_label = None
            active_verse_num = None
            active_verse_lines = []
            return

        raw_usfm = "\n".join(active_verse_lines).strip()
        text_display, text_clean, footnotes, cross_refs, strongs_count = _clean_inline_usfm(
            raw_usfm
        )
        is_omitted = False
        if not text_clean:
            if footnotes:
                is_omitted = True
            else:
                issues.append(
                    ParseIssue(
                        severity="warning",
                        file_name=file_name,
                        line_number=active_verse_start_line,
                        message=f"Empty clean text at {book_code} {current_chapter.chapter_number}:{active_verse_label}",
                    )
                )

        current_chapter.verses.append(
            ParsedVerse(
                chapter_number=current_chapter.chapter_number,
                verse_number=active_verse_num,
                verse_label=active_verse_label,
                text_display=text_display,
                text_clean=text_clean,
                raw_usfm=raw_usfm,
                footnotes=footnotes,
                cross_references=cross_refs,
                strongs_count=strongs_count,
                is_omitted=is_omitted,
            )
        )
        active_verse_label = None
        active_verse_num = None
        active_verse_lines = []

    for idx, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line:
            continue

        if not line.startswith("\\"):
            if active_verse_label is not None:
                active_verse_lines.append(line)
            continue

        # Check chapter marker
        chap_match = _CHAPTER_RE.match(line)
        if chap_match:
            flush_verse()
            raw_chap = chap_match.group(1).strip()
            if not raw_chap.isdigit():
                issues.append(
                    ParseIssue(
                        severity="error",
                        file_name=file_name,
                        line_number=idx,
                        message=f"Malformed chapter number '{raw_chap}'",
                    )
                )
                continue
            chap_num = int(raw_chap)
            if chap_num in seen_chapters:
                issues.append(
                    ParseIssue(
                        severity="error",
                        file_name=file_name,
                        line_number=idx,
                        message=f"Duplicate chapter {chap_num} in {book_code or file_name}",
                    )
                )
            seen_chapters.add(chap_num)
            seen_verses_in_chapter = set()
            current_chapter = ParsedChapter(
                chapter_number=chap_num,
                chapter_label=raw_chap,
            )
            chapters.append(current_chapter)
            continue

        # Check verse marker
        verse_match = _VERSE_RE.match(line)
        if verse_match:
            flush_verse()
            v_label = verse_match.group(1).strip()
            v_body = (verse_match.group(2) or "").strip()
            v_num = parse_verse_number(v_label)

            if current_chapter is None:
                issues.append(
                    ParseIssue(
                        severity="error",
                        file_name=file_name,
                        line_number=idx,
                        message=f"Verse '{v_label}' encountered before any chapter marker",
                    )
                )
                continue
            if v_num is None:
                issues.append(
                    ParseIssue(
                        severity="error",
                        file_name=file_name,
                        line_number=idx,
                        message=f"Malformed verse reference '{v_label}' in chapter {current_chapter.chapter_number}",
                    )
                )
                continue
            if v_label in seen_verses_in_chapter:
                issues.append(
                    ParseIssue(
                        severity="error",
                        file_name=file_name,
                        line_number=idx,
                        message=f"Duplicate verse reference {current_chapter.chapter_number}:{v_label}",
                    )
                )
                continue

            seen_verses_in_chapter.add(v_label)
            active_verse_label = v_label
            active_verse_num = v_num
            active_verse_start_line = idx
            if v_body:
                active_verse_lines.append(v_body)
            continue

        marker_match = _LINE_MARKER_RE.match(line)
        if not marker_match:
            issues.append(
                ParseIssue(
                    severity="warning",
                    file_name=file_name,
                    line_number=idx,
                    message=f"Unparsed line starting with backslash: {line[:60]}",
                )
            )
            continue

        marker = marker_match.group(1)
        payload = (marker_match.group(2) or "").strip()

        if marker == "id":
            parts = payload.split()
            book_code = parts[0].upper() if parts else ""
            if not book_code:
                issues.append(
                    ParseIssue(
                        severity="error",
                        file_name=file_name,
                        line_number=idx,
                        message="Missing book code in \\id marker",
                    )
                )
        elif marker == "h":
            header_h = payload
        elif marker == "toc1":
            toc1 = payload
        elif marker == "toc2":
            toc2 = payload
        elif marker == "toc3":
            toc3 = payload
        elif marker == "mt1":
            mt1 = payload
        elif marker == "cp":
            if current_chapter is not None and payload:
                current_chapter.chapter_label = payload
        elif marker == "d":
            flush_verse()
            if current_chapter is not None and payload and not current_chapter.verses:
                _, clean_desc, _, _, _ = _clean_inline_usfm(payload)
                current_chapter.superscription = (
                    f"{current_chapter.superscription} {clean_desc}".strip()
                    if current_chapter.superscription
                    else clean_desc
                )
        elif marker in _PARAGRAPH_BREAK_MARKERS:
            if active_verse_label is not None and payload:
                active_verse_lines.append(payload)
        elif marker in _BOUNDARY_HEADING_MARKERS:
            flush_verse()
        elif marker in _HEADER_MARKERS:
            continue
        elif active_verse_label is not None:
            # Inline character marker starting at the beginning of a wrapped line (e.g., \w or \wj)
            active_verse_lines.append(line)
        else:
            issues.append(
                ParseIssue(
                    severity="warning",
                    file_name=file_name,
                    line_number=idx,
                    message=f"Unhandled structural USFM marker '\\{marker}' outside verse",
                )
            )

    flush_verse()

    is_scripture = bool(book_code) and book_code not in NON_SCRIPTURE_BOOK_CODES
    section = classify_book_section(book_code) if is_scripture else None
    if is_scripture and section is None:
        issues.append(
            ParseIssue(
                severity="warning",
                file_name=file_name,
                line_number=1,
                message=f"Unknown scripture section for book code '{book_code}'",
            )
        )

    display_name = toc2 or header_h or mt1 or book_code or file_name
    return ParsedBook(
        file_name=file_name,
        file_prefix=_extract_file_prefix(file_name),
        code=book_code,
        name=display_name,
        long_name=toc1,
        short_name=toc3,
        section=section,
        is_scripture=is_scripture,
        chapters=chapters,
        issues=issues,
    )
