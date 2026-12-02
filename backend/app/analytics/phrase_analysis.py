"""Exact word and multi-word phrase matching with biblical reference output."""

from collections.abc import Iterable
from dataclasses import dataclass

from app.analytics.text_processing import tokenize_words


@dataclass(frozen=True)
class PhraseMatchReference:
    verse_id: int
    book_id: int
    book_code: str
    book_name: str
    chapter_number: int
    verse_number: int
    verse_label: str
    canonical_order: int
    match_count: int
    text_display: str
    text_clean: str


@dataclass(frozen=True)
class PhraseAnalysisResult:
    query_phrase: str
    normalized_tokens: list[str]
    total_occurrences: int
    matching_verses_count: int
    matches: list[PhraseMatchReference]


def count_token_sequence_occurrences(tokens: list[str], needle: list[str]) -> int:
    """Count non-overlapping exact contiguous occurrences of needle in tokens."""
    n_len = len(needle)
    if n_len == 0 or len(tokens) < n_len:
        return 0
    if n_len == 1:
        target = needle[0]
        return sum(1 for tok in tokens if tok == target)

    count = 0
    i = 0
    limit = len(tokens) - n_len
    while i <= limit:
        if tokens[i : i + n_len] == needle:
            count += 1
            i += n_len
        else:
            i += 1
    return count


def analyze_phrase_matches(
    phrase: str,
    candidate_verses: Iterable[tuple[int, int, str, str, int, int, str, int, str, str]],
    *,
    limit: int = 50,
    offset: int = 0,
) -> PhraseAnalysisResult:
    """
    Evaluate exact word-boundary phrase occurrences across candidate verses.

    candidate_verses tuple fields:
    (verse_id, book_id, book_code, book_name, chapter_number, verse_number,
     verse_label, canonical_order, text_display, text_clean)
    """
    needle = tokenize_words(phrase, exclude_stopwords=False)
    if not needle:
        raise ValueError("Search phrase must contain at least one alphanumeric token.")

    total_occurrences = 0
    matched_refs: list[PhraseMatchReference] = []

    for (
        verse_id,
        book_id,
        book_code,
        book_name,
        chapter_number,
        verse_number,
        verse_label,
        canonical_order,
        text_display,
        text_clean,
    ) in candidate_verses:
        verse_tokens = tokenize_words(text_clean, exclude_stopwords=False)
        hits = count_token_sequence_occurrences(verse_tokens, needle)
        if hits > 0:
            total_occurrences += hits
            matched_refs.append(
                PhraseMatchReference(
                    verse_id=verse_id,
                    book_id=book_id,
                    book_code=book_code,
                    book_name=book_name,
                    chapter_number=chapter_number,
                    verse_number=verse_number,
                    verse_label=verse_label,
                    canonical_order=canonical_order,
                    match_count=hits,
                    text_display=text_display,
                    text_clean=text_clean,
                )
            )

    sliced = matched_refs[offset : offset + limit]
    return PhraseAnalysisResult(
        query_phrase=phrase,
        normalized_tokens=needle,
        total_occurrences=total_occurrences,
        matching_verses_count=len(matched_refs),
        matches=sliced,
    )
