"""Deterministic text normalisation and tokenisation for biblical analytics.

Tokenisation standard:
1. Input uses normalised ``text_clean`` (USFM markup, footnotes, and cross-references removed);
   original ``text_display`` and ``raw_usfm`` records are never mutated.
2. Curly/typographic apostrophes (``’``, ``‘``, ``ʼ``) are normalised to ASCII ``'``.
3. Text is lowercased via ``str.casefold()``.
4. Word tokens match ``[^\\W_]+(?:'[^\\W_]+)*`` — Unicode alphanumeric sequences
   preserving internal apostrophes (e.g., ``god's``, ``didn't``) while stripping
   leading/trailing punctuation and splitting across spaces, hyphens, and em-dashes.
5. Stopword filtering is strictly opt-in (``exclude_stopwords=True``).
"""

import re
from collections.abc import Iterable

_APOSTROPHE_TRANS = str.maketrans({
    "\u2019": "'",  # right single quotation mark
    "\u2018": "'",  # left single quotation mark
    "\u02bc": "'",  # modifier letter apostrophe
})

_WORD_RE = re.compile(r"[^\W_]+(?:'[^\W_]+)*", re.UNICODE)

TOKENIZATION_METHOD = (
    "Lowercase casefold, normalise typographic apostrophes to ASCII ', "
    "extract word tokens matching [^\\W_]+(?:'[^\\W_]+)* (preserving internal "
    "contractions/possessives and splitting on whitespace, punctuation, and dashes)."
)

# Deterministic English function-word list used only when exclude_stopwords=True.
DEFAULT_ENGLISH_STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "about", "above", "after", "again", "against", "all", "am", "an", "and",
        "any", "are", "as", "at", "be", "because", "been", "before", "being", "below",
        "between", "both", "but", "by", "can", "could", "did", "do", "does", "doing",
        "down", "during", "each", "even", "every", "few", "for", "from", "further",
        "had", "has", "have", "having", "he", "her", "here", "hers", "herself", "him",
        "himself", "his", "how", "i", "if", "in", "into", "is", "it", "its", "itself",
        "just", "let", "may", "me", "might", "more", "most", "much", "must", "my",
        "myself", "neither", "no", "nor", "not", "now", "of", "off", "on", "once",
        "only", "or", "other", "our", "ours", "ourselves", "out", "over", "own",
        "same", "shall", "she", "should", "so", "some", "such", "than", "that",
        "the", "their", "theirs", "them", "themselves", "then", "there", "these",
        "they", "this", "those", "though", "through", "to", "too", "under", "until",
        "up", "upon", "us", "very", "was", "we", "were", "what", "when", "where",
        "whether", "which", "while", "who", "whom", "whose", "why", "will", "with",
        "within", "without", "would", "ye", "yet", "you", "your", "yours",
        "yourself", "yourselves",
    }
)


def normalize_text(text: str) -> str:
    """Normalise typographic apostrophes and apply Unicode casefolding."""
    return text.translate(_APOSTROPHE_TRANS).casefold()


def tokenize_words(
    text: str,
    *,
    exclude_stopwords: bool = False,
    stopwords: frozenset[str] | None = None,
) -> list[str]:
    """Extract deterministic word tokens from text, optionally filtering stopwords."""
    if not text:
        return []
    normalized = normalize_text(text)
    tokens = _WORD_RE.findall(normalized)
    if not exclude_stopwords:
        return tokens
    active_stopwords = stopwords if stopwords is not None else DEFAULT_ENGLISH_STOPWORDS
    return [tok for tok in tokens if tok not in active_stopwords]


def iter_tokens(
    texts: Iterable[str],
    *,
    exclude_stopwords: bool = False,
    stopwords: frozenset[str] | None = None,
) -> list[str]:
    """Tokenise an iterable of verse strings into a flat token list."""
    active_stopwords = (
        (stopwords if stopwords is not None else DEFAULT_ENGLISH_STOPWORDS)
        if exclude_stopwords
        else None
    )
    out: list[str] = []
    for text in texts:
        if not text:
            continue
        tokens = _WORD_RE.findall(normalize_text(text))
        if active_stopwords is not None:
            out.extend(tok for tok in tokens if tok not in active_stopwords)
        else:
            out.extend(tokens)
    return out
