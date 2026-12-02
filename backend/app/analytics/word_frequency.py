"""Word frequency, ranking, and share computations using Pandas."""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

import pandas as pd

from app.analytics.text_processing import tokenize_words


@dataclass(frozen=True)
class WordFrequencyEntry:
    rank: int
    word: str
    count: int
    percentage: float


@dataclass(frozen=True)
class WordFrequencyResult:
    total_tokens: int
    unique_tokens: int
    filtered_unique_tokens: int
    items: list[WordFrequencyEntry]


def compute_word_frequencies(
    texts: Iterable[str],
    *,
    exclude_stopwords: bool = False,
    order: str = "most",
    min_frequency: int = 1,
    limit: int = 50,
    offset: int = 0,
) -> WordFrequencyResult:
    """Compute word counts, percentages, and 1-based frequency ranks over texts."""
    if order not in {"most", "least"}:
        raise ValueError("order must be 'most' or 'least'")
    if min_frequency < 1:
        raise ValueError("min_frequency must be >= 1")

    counts: Counter[str] = Counter()
    total_tokens = 0
    for text in texts:
        tokens = tokenize_words(text, exclude_stopwords=exclude_stopwords)
        total_tokens += len(tokens)
        counts.update(tokens)

    if total_tokens == 0 or not counts:
        return WordFrequencyResult(
            total_tokens=0,
            unique_tokens=0,
            filtered_unique_tokens=0,
            items=[],
        )

    df = pd.DataFrame(counts.items(), columns=["word", "count"])
    df["percentage"] = (df["count"] / float(total_tokens) * 100.0).round(4)

    # Dense/competition rank by global descending frequency so least-frequent views
    # still reflect true corpus rank.
    df = df.sort_values(by=["count", "word"], ascending=[False, True], kind="mergesort").reset_index(
        drop=True
    )
    df["rank"] = df["count"].rank(method="min", ascending=False).astype(int)

    if min_frequency > 1:
        df = df[df["count"] >= min_frequency]

    if order == "least":
        df = df.sort_values(by=["count", "word"], ascending=[True, True], kind="mergesort")

    filtered_total = int(len(df))
    sliced = df.iloc[offset : offset + limit]

    items = [
        WordFrequencyEntry(
            rank=int(row.rank),
            word=str(row.word),
            count=int(row.count),
            percentage=float(row.percentage),
        )
        for row in sliced.itertuples(index=False)
    ]

    return WordFrequencyResult(
        total_tokens=total_tokens,
        unique_tokens=len(counts),
        filtered_unique_tokens=filtered_total,
        items=items,
    )
