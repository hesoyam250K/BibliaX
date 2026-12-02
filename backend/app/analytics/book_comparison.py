"""Multi-book comparative lexical and statistical analysis."""

from collections import Counter
from dataclasses import dataclass
import math

from app.analytics.text_processing import tokenize_words
from app.analytics.vocabulary import compute_pairwise_vocabulary_overlap
from app.analytics.word_frequency import WordFrequencyEntry


@dataclass(frozen=True)
class BookComparisonProfile:
    book_id: int
    book_code: str
    book_name: str
    section: str
    chapter_count: int
    verse_count: int
    total_words: int
    unique_words: int
    type_token_ratio: float
    root_ttr: float
    avg_words_per_verse: float
    top_words: list[WordFrequencyEntry]


@dataclass(frozen=True)
class PairwiseBookOverlap:
    book_a: str
    book_b: str
    shared_unique_words: int
    union_unique_words: int
    jaccard_similarity: float
    dice_coefficient: float
    top_shared_words: list[str]


@dataclass(frozen=True)
class BookComparisonResult:
    books: list[BookComparisonProfile]
    pairwise_overlaps: list[PairwiseBookOverlap]
    common_vocabulary_count: int
    common_vocabulary_sample: list[str]


def compare_books(
    book_records: list[tuple[int, str, str, str, int]],
    verses_by_book: dict[str, list[str]],
    *,
    exclude_stopwords: bool = False,
    top_n_words: int = 10,
) -> BookComparisonResult:
    """
    Compare multiple books on word counts, vocabulary, diversity, top terms, and overlap.

    book_records: [(book_id, code, name, section, chapter_count)]
    """
    profiles: list[BookComparisonProfile] = []
    vocab_sets: dict[str, set[str]] = {}
    counts_by_book: dict[str, Counter[str]] = {}
    combined_counts: Counter[str] = Counter()

    for book_id, code, name, section, chapter_count in book_records:
        verses = verses_by_book.get(code, [])
        counter: Counter[str] = Counter()
        total_words = 0
        for text in verses:
            tokens = tokenize_words(text, exclude_stopwords=exclude_stopwords)
            total_words += len(tokens)
            counter.update(tokens)

        counts_by_book[code] = counter
        vocab_sets[code] = set(counter.keys())
        combined_counts.update(counter)

        unique_words = len(counter)
        ttr = round(unique_words / total_words, 6) if total_words else 0.0
        root_ttr = round(unique_words / math.sqrt(total_words), 4) if total_words else 0.0
        avg_w = round(total_words / len(verses), 3) if verses else 0.0

        sorted_words = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:top_n_words]
        top_entries = [
            WordFrequencyEntry(
                rank=idx,
                word=w,
                count=c,
                percentage=round((c / total_words) * 100.0, 4) if total_words else 0.0,
            )
            for idx, (w, c) in enumerate(sorted_words, start=1)
        ]

        profiles.append(
            BookComparisonProfile(
                book_id=book_id,
                book_code=code,
                book_name=name,
                section=section,
                chapter_count=chapter_count,
                verse_count=len(verses),
                total_words=total_words,
                unique_words=unique_words,
                type_token_ratio=ttr,
                root_ttr=root_ttr,
                avg_words_per_verse=avg_w,
                top_words=top_entries,
            )
        )

    overlaps: list[PairwiseBookOverlap] = []
    codes = [b[1] for b in book_records]
    for i in range(len(codes)):
        for j in range(i + 1, len(codes)):
            c_a, c_b = codes[i], codes[j]
            pair_counts = counts_by_book[c_a] + counts_by_book[c_b]
            ov = compute_pairwise_vocabulary_overlap(
                vocab_sets[c_a],
                vocab_sets[c_b],
                counts_combined=pair_counts,
                sample_limit=15,
            )
            overlaps.append(
                PairwiseBookOverlap(
                    book_a=c_a,
                    book_b=c_b,
                    shared_unique_words=ov.shared_unique_words,
                    union_unique_words=ov.union_unique_words,
                    jaccard_similarity=ov.jaccard_similarity,
                    dice_coefficient=ov.dice_coefficient,
                    top_shared_words=ov.sample_shared_words,
                )
            )

    if codes:
        common_vocab = set.intersection(*(vocab_sets[c] for c in codes))
        common_sorted = sorted(common_vocab, key=lambda w: (-combined_counts[w], w))
    else:
        common_vocab = set()
        common_sorted = []

    return BookComparisonResult(
        books=profiles,
        pairwise_overlaps=overlaps,
        common_vocabulary_count=len(common_vocab),
        common_vocabulary_sample=common_sorted[:25],
    )
