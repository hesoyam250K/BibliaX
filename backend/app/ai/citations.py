"""Citation extraction and verification against retrieved passage evidence."""

from dataclasses import dataclass
import re

from app.search.retrieval import RetrievedPassage

_CITATION_RE = re.compile(
    r"\[([A-Za-z0-9_-]+)\s*\|\s*([A-Za-z0-9 .'()-]+?)\s+(\d+):([^\]]+)\]"
)


def _expand_verse_labels(raw_label: str) -> list[str]:
    """Expand '1-3' or '2, 20' into individual verse labels alongside the raw label."""
    cleaned = raw_label.strip().lower()
    if "," not in cleaned and not re.match(r"^\d+\s*[-–]\s*\d+$", cleaned):
        return [cleaned]
    expanded: list[str] = []
    for part in cleaned.split(","):
        token = part.strip()
        range_m = re.match(r"^(\d+)\s*[-–]\s*(\d+)$", token)
        if range_m:
            lo, hi = int(range_m.group(1)), int(range_m.group(2))
            if lo <= hi and hi - lo <= 20:
                expanded.extend(str(n) for n in range(lo, hi + 1))
                continue
        if token:
            expanded.append(token)
    return expanded or [cleaned]


@dataclass(frozen=True)
class CitationVerificationResult:
    verified_passages: list[RetrievedPassage]
    unverified_citations: list[str]


def verify_citations(
    answer_text: str, retrieved_passages: list[RetrievedPassage]
) -> CitationVerificationResult:
    """
    Verify that [EDITION | Book Chapter:Verse] (and direct Book Chapter:Verse
    for retrieved books) citations in answer_text match retrieved passages.
    """
    by_name: dict[tuple[str, str, int, str], RetrievedPassage] = {}
    by_code: dict[tuple[str, str, int, str], RetrievedPassage] = {}
    book_names_present: set[str] = set()
    default_ed: str | None = None
    for p in retrieved_passages:
        ed = p.edition_code.upper()
        default_ed = default_ed or ed
        b_lower = p.book_name.lower()
        book_names_present.add(b_lower)
        by_name[(ed, b_lower, p.chapter_number, p.verse_label.lower())] = p
        by_code[(ed, p.book_code.lower(), p.chapter_number, p.verse_label.lower())] = p

    verified: list[RetrievedPassage] = []
    seen_verse_ids: set[int] = set()
    unverified: list[str] = []
    seen_unverified: set[str] = set()
    covered_spans: list[tuple[int, int]] = []

    def _add_verified(passage: RetrievedPassage) -> None:
        if passage.verse_id not in seen_verse_ids:
            seen_verse_ids.add(passage.verse_id)
            verified.append(passage)

    for match in _CITATION_RE.finditer(answer_text):
        covered_spans.append(match.span())
        raw = match.group(0)
        ed = match.group(1).strip().upper()
        book_ref = match.group(2).strip().lower()
        chapter = int(match.group(3))
        verse_raw = match.group(4).strip().lower()

        exact = by_name.get((ed, book_ref, chapter, verse_raw)) or by_code.get(
            (ed, book_ref, chapter, verse_raw)
        )
        if exact is not None:
            _add_verified(exact)
            continue

        sub_labels = _expand_verse_labels(verse_raw)
        sub_found: list[RetrievedPassage] = []
        all_matched = bool(sub_labels)
        for lbl in sub_labels:
            item = by_name.get((ed, book_ref, chapter, lbl)) or by_code.get(
                (ed, book_ref, chapter, lbl)
            )
            if item is None:
                all_matched = False
                break
            sub_found.append(item)

        if all_matched and sub_found:
            for item in sub_found:
                _add_verified(item)
        elif raw not in seen_unverified:
            seen_unverified.add(raw)
            unverified.append(raw)

    if book_names_present and default_ed:
        books_alt = "|".join(
            re.escape(name) for name in sorted(book_names_present, key=len, reverse=True)
        )
        plain_re = re.compile(
            rf"\b({books_alt})\s+(\d+):(\d+(?:\s*[-–]\s*\d+)?)\b",
            re.IGNORECASE,
        )
        for match in plain_re.finditer(answer_text):
            s_idx, e_idx = match.span()
            if any(cs <= s_idx and e_idx <= ce for cs, ce in covered_spans):
                continue
            b_ref = match.group(1).strip().lower()
            chapter = int(match.group(2))
            for lbl in _expand_verse_labels(match.group(3)):
                found = by_name.get((default_ed, b_ref, chapter, lbl))
                if found is not None:
                    _add_verified(found)

    return CitationVerificationResult(
        verified_passages=verified,
        unverified_citations=unverified,
    )
