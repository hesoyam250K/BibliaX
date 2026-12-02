"""Vocabulary richness, frequency-bucket distribution, and overlap metrics."""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
import math

import numpy as np

from app.analytics.text_processing import tokenize_words


@dataclass(frozen=True)
class FrequencyBucket:
    label: str
    min_count: int
    max_count: int | None
    unique_words: int
    total_occurrences: int


@dataclass(frozen=True)
class VocabularyAnalysisResult:
    total_words: int
    unique_words: int
    type_token_ratio: float
    root_ttr: float
    hapax_legomena_count: int
    hapax_ratio: float
    mean_word_length: float
    median_word_frequency: float
    distribution_buckets: list[FrequencyBucket]


@dataclass(frozen=True)
class VocabularyOverlapResult:
    shared_unique_words: int
    union_unique_words: int
    jaccard_similarity: float
    dice_coefficient: float
    sample_shared_words: list[str]


_DEFAULT_BUCKETS: tuple[tuple[str, int, int | None], ...] = (
    ("1 (hapax)", 1, 1),
    ("2-5", 2, 5),
    ("6-20", 6, 20),
    ("21-100", 21, 100),
    ("101+", 101, None),
)


def compute_vocabulary_analysis(
    texts: Iterable[str],
    *,
    exclude_stopwords: bool = False,
) -> VocabularyAnalysisResult:
    """Compute vocabulary richness, hapax legomena, and frequency distribution."""
    counts: Counter[str] = Counter()
    total_words = 0
    char_sum = 0

    for text in texts:
        tokens = tokenize_words(text, exclude_stopwords=exclude_stopwords)
        if not tokens:
            continue
        total_words += len(tokens)
        char_sum += sum(len(t) for t in tokens)
        counts.update(tokens)

    unique_words = len(counts)
    if total_words == 0 or unique_words == 0:
        return VocabularyAnalysisResult(
            total_words=0,
            unique_words=0,
            type_token_ratio=0.0,
            root_ttr=0.0,
            hapax_legomena_count=0,
            hapax_ratio=0.0,
            mean_word_length=0.0,
            median_word_frequency=0.0,
            distribution_buckets=[
                FrequencyBucket(label=lbl, min_count=lo, max_count=hi, unique_words=0, total_occurrences=0)
                for lbl, lo, hi in _DEFAULT_BUCKETS
            ],
        )

    freqs = np.fromiter(counts.values(), dtype=np.int64, count=unique_words)
    hapax_count = int(np.sum(freqs == 1))

    buckets: list[FrequencyBucket] = []
    for label, lo, hi in _DEFAULT_BUCKETS:
        if hi is None:
            mask = freqs >= lo
        else:
            mask = (freqs >= lo) & (freqs <= hi)
        matched = freqs[mask]
        buckets.append(
            FrequencyBucket(
                label=label,
                min_count=lo,
                max_count=hi,
                unique_words=int(matched.size),
                total_occurrences=int(np.sum(matched)) if matched.size else 0,
            )
        )

    return VocabularyAnalysisResult(
        total_words=total_words,
        unique_words=unique_words,
        type_token_ratio=round(unique_words / total_words, 6),
        root_ttr=round(unique_words / math.sqrt(total_words), 4),
        hapax_legomena_count=hapax_count,
        hapax_ratio=round(hapax_count / unique_words, 6),
        mean_word_length=round(char_sum / total_words, 4),
        median_word_frequency=float(np.median(freqs)),
        distribution_buckets=buckets,
    )


def compute_pairwise_vocabulary_overlap(
    vocab_a: set[str],
    vocab_b: set[str],
    *,
    counts_combined: Counter[str] | None = None,
    sample_limit: int = 20,
) -> VocabularyOverlapResult:
    """Compute exact lexical overlap metrics between two vocabulary sets."""
    if not vocab_a and not vocab_b:
        return VocabularyOverlapResult(
            shared_unique_words=0,
            union_unique_words=0,
            jaccard_similarity=0.0,
            dice_coefficient=0.0,
            sample_shared_words=[],
        )

    shared = vocab_a & vocab_b
    union_count = len(vocab_a | vocab_b)
    shared_count = len(shared)
    jaccard = round(shared_count / union_count, 6) if union_count else 0.0
    denom = len(vocab_a) + len(vocab_b)
    dice = round((2 * shared_count) / denom, 6) if denom else 0.0

    if counts_combined is not None:
        ordered_shared = sorted(shared, key=lambda w: (-counts_combined[w], w))
    else:
        ordered_shared = sorted(shared)

    return VocabularyOverlapResult(
        shared_unique_words=shared_count,
        union_unique_words=union_count,
        jaccard_similarity=jaccard,
        dice_coefficient=dice,
        sample_shared_words=ordered_shared[:sample_limit],
    )
