"""Citation extraction and verification against retrieved passage evidence."""

from dataclasses import dataclass
import re

from app.search.retrieval import RetrievedPassage

_CITATION_RE = re.compile(
    r"\[([A-Za-z0-9_-]+)\s*\|\s*([A-Za-z0-9 .'-]+?)\s+(\d+):([^\]]+)\]"
)


@dataclass(frozen=True)
class CitationVerificationResult:
    verified_passages: list[RetrievedPassage]
    unverified_citations: list[str]


def verify_citations(
    answer_text: str, retrieved_passages: list[RetrievedPassage]
) -> CitationVerificationResult:
    """
    Verify that every [EDITION | Book Chapter:Verse] citation in answer_text
    matches an actual passage retrieved for this turn.
    """
    by_name: dict[tuple[str, str, int, str], RetrievedPassage] = {}
    by_code: dict[tuple[str, str, int, str], RetrievedPassage] = {}
    for p in retrieved_passages:
        ed = p.edition_code.upper()
        by_name[(ed, p.book_name.lower(), p.chapter_number, p.verse_label.lower())] = p
        by_code[(ed, p.book_code.lower(), p.chapter_number, p.verse_label.lower())] = p

    verified: list[RetrievedPassage] = []
    seen_verse_ids: set[int] = set()
    unverified: list[str] = []
    seen_unverified: set[str] = set()

    for match in _CITATION_RE.finditer(answer_text):
        raw = match.group(0)
        ed = match.group(1).strip().upper()
        book_ref = match.group(2).strip().lower()
        chapter = int(match.group(3))
        verse_lbl = match.group(4).strip().lower()

        found = by_name.get((ed, book_ref, chapter, verse_lbl)) or by_code.get(
            (ed, book_ref, chapter, verse_lbl)
        )
        if found is not None:
            if found.verse_id not in seen_verse_ids:
                seen_verse_ids.add(found.verse_id)
                verified.append(found)
        else:
            if raw not in seen_unverified:
                seen_unverified.add(raw)
                unverified.append(raw)

    return CitationVerificationResult(
        verified_passages=verified,
        unverified_citations=unverified,
    )
