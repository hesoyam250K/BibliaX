"""Book, chapter, and verse length / distribution statistics using Pandas & NumPy."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
import math

import numpy as np

from app.analytics.text_processing import tokenize_words


@dataclass(frozen=True)
class DistributionSummary:
    count: int
    mean: float
    std: float
    min: float
    p25: float
    median: float
    p75: float
    p90: float
    max: float


@dataclass(frozen=True)
class BookStatisticsEntry:
    book_id: int
    book_code: str
    book_name: str
    section: str
    book_order: int
    chapter_count: int
    verse_count: int
    non_empty_verse_count: int
    total_words: int
    unique_words: int
    lexical_diversity_ttr: float
    avg_words_per_verse: float
    median_words_per_verse: float
    std_words_per_verse: float
    min_words_per_verse: int
    max_words_per_verse: int
    avg_verse_char_length: float


@dataclass(frozen=True)
class ChapterStatisticsEntry:
    chapter_id: int
    book_id: int
    book_code: str
    book_name: str
    chapter_number: int
    chapter_label: str
    verse_count: int
    non_empty_verse_count: int
    total_words: int
    unique_words: int
    lexical_diversity_ttr: float
    avg_words_per_verse: float
    avg_verse_char_length: float


def summarize_distribution(values: list[int] | list[float] | np.ndarray) -> DistributionSummary:
    """Compute descriptive summary statistics over a numeric sequence."""
    arr = np.asarray(values, dtype=np.float64)
    if arr.size == 0:
        return DistributionSummary(
            count=0,
            mean=0.0,
            std=0.0,
            min=0.0,
            p25=0.0,
            median=0.0,
            p75=0.0,
            p90=0.0,
            max=0.0,
        )
    p25, med, p75, p90 = np.percentile(arr, [25, 50, 75, 90])
    return DistributionSummary(
        count=int(arr.size),
        mean=round(float(np.mean(arr)), 4),
        std=round(float(np.std(arr, ddof=0)), 4),
        min=round(float(np.min(arr)), 4),
        p25=round(float(p25), 4),
        median=round(float(med), 4),
        p75=round(float(p75), 4),
        p90=round(float(p90), 4),
        max=round(float(np.max(arr)), 4),
    )


def compute_book_statistics(
    book_rows: list[tuple[int, str, str, str, int, int]],
    verse_rows: Iterable[tuple[int, str]],
    *,
    exclude_stopwords: bool = False,
) -> tuple[list[BookStatisticsEntry], DistributionSummary]:
    """
    Compute per-book word, verse, and distribution statistics.

    book_rows: [(book_id, code, name, section, book_order, chapter_count)]
    verse_rows: [(book_id, text_clean)]
    """
    word_counts_per_verse: dict[int, list[int]] = defaultdict(list)
    char_lengths_per_verse: dict[int, list[int]] = defaultdict(list)
    vocab_per_book: dict[int, set[str]] = defaultdict(set)
    non_empty_verses: dict[int, int] = defaultdict(int)

    for book_id, text_clean in verse_rows:
        tokens = tokenize_words(text_clean, exclude_stopwords=exclude_stopwords)
        word_counts_per_verse[book_id].append(len(tokens))
        char_lengths_per_verse[book_id].append(len(text_clean))
        if text_clean:
            non_empty_verses[book_id] += 1
        if tokens:
            vocab_per_book[book_id].update(tokens)

    entries: list[BookStatisticsEntry] = []
    all_book_word_totals: list[int] = []

    for book_id, code, name, section, book_order, chapter_count in book_rows:
        w_list = word_counts_per_verse.get(book_id, [])
        c_list = char_lengths_per_verse.get(book_id, [])
        verse_count = len(w_list)
        w_arr = np.asarray(w_list, dtype=np.int64)
        c_arr = np.asarray(c_list, dtype=np.int64)

        total_words = int(np.sum(w_arr)) if w_arr.size else 0
        unique_words = len(vocab_per_book.get(book_id, set()))
        ttr = round(unique_words / total_words, 6) if total_words else 0.0
        all_book_word_totals.append(total_words)

        entries.append(
            BookStatisticsEntry(
                book_id=book_id,
                book_code=code,
                book_name=name,
                section=section,
                book_order=book_order,
                chapter_count=chapter_count,
                verse_count=verse_count,
                non_empty_verse_count=non_empty_verses.get(book_id, 0),
                total_words=total_words,
                unique_words=unique_words,
                lexical_diversity_ttr=ttr,
                avg_words_per_verse=round(float(np.mean(w_arr)), 3) if w_arr.size else 0.0,
                median_words_per_verse=round(float(np.median(w_arr)), 3) if w_arr.size else 0.0,
                std_words_per_verse=round(float(np.std(w_arr, ddof=0)), 3) if w_arr.size else 0.0,
                min_words_per_verse=int(np.min(w_arr)) if w_arr.size else 0,
                max_words_per_verse=int(np.max(w_arr)) if w_arr.size else 0,
                avg_verse_char_length=round(float(np.mean(c_arr)), 3) if c_arr.size else 0.0,
            )
        )

    dist = summarize_distribution(all_book_word_totals)
    return entries, dist


def compute_chapter_statistics(
    chapter_rows: list[tuple[int, int, str, str, int, str]],
    verse_rows: Iterable[tuple[int, str]],
    *,
    exclude_stopwords: bool = False,
) -> tuple[list[ChapterStatisticsEntry], DistributionSummary]:
    """
    Compute per-chapter word, verse, and character-length statistics.

    chapter_rows: [(chapter_id, book_id, book_code, book_name, chapter_number, chapter_label)]
    verse_rows: [(chapter_id, text_clean)]
    """
    word_counts: dict[int, list[int]] = defaultdict(list)
    char_lengths: dict[int, list[int]] = defaultdict(list)
    vocab_per_chapter: dict[int, set[str]] = defaultdict(set)
    non_empty_verses: dict[int, int] = defaultdict(int)

    for chapter_id, text_clean in verse_rows:
        tokens = tokenize_words(text_clean, exclude_stopwords=exclude_stopwords)
        word_counts[chapter_id].append(len(tokens))
        char_lengths[chapter_id].append(len(text_clean))
        if text_clean:
            non_empty_verses[chapter_id] += 1
        if tokens:
            vocab_per_chapter[chapter_id].update(tokens)

    entries: list[ChapterStatisticsEntry] = []
    chapter_word_totals: list[int] = []

    for ch_id, b_id, b_code, b_name, ch_num, ch_label in chapter_rows:
        w_arr = np.asarray(word_counts.get(ch_id, []), dtype=np.int64)
        c_arr = np.asarray(char_lengths.get(ch_id, []), dtype=np.int64)
        verse_count = int(w_arr.size)
        total_words = int(np.sum(w_arr)) if verse_count else 0
        unique_words = len(vocab_per_chapter.get(ch_id, set()))
        ttr = round(unique_words / total_words, 6) if total_words else 0.0
        chapter_word_totals.append(total_words)

        entries.append(
            ChapterStatisticsEntry(
                chapter_id=ch_id,
                book_id=b_id,
                book_code=b_code,
                book_name=b_name,
                chapter_number=ch_num,
                chapter_label=ch_label,
                verse_count=verse_count,
                non_empty_verse_count=non_empty_verses.get(ch_id, 0),
                total_words=total_words,
                unique_words=unique_words,
                lexical_diversity_ttr=ttr,
                avg_words_per_verse=round(float(np.mean(w_arr)), 3) if verse_count else 0.0,
                avg_verse_char_length=round(float(np.mean(c_arr)), 3) if verse_count else 0.0,
            )
        )

    dist = summarize_distribution(chapter_word_totals)
    return entries, dist
