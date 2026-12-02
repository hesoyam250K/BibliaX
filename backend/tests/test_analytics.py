"""Unit tests verifying deterministic tokenisation, frequencies, vocabulary, and stats."""

import math

from app.analytics.book_comparison import compare_books
from app.analytics.passage_statistics import compute_book_statistics, compute_chapter_statistics
from app.analytics.phrase_analysis import analyze_phrase_matches
from app.analytics.text_processing import normalize_text, tokenize_words
from app.analytics.vocabulary import compute_vocabulary_analysis
from app.analytics.word_frequency import compute_word_frequencies


def test_tokenization_punctuation_apostrophes_and_case():
    raw = "In the beginning, God’s Word—clear and true—didn’t fail; heavens’ light!"
    assert normalize_text("God’s ‘Word’") == "god's 'word'"

    tokens = tokenize_words(raw, exclude_stopwords=False)
    assert tokens == [
        "in",
        "the",
        "beginning",
        "god's",
        "word",
        "clear",
        "and",
        "true",
        "didn't",
        "fail",
        "heavens",
        "light",
    ]

    filtered = tokenize_words(raw, exclude_stopwords=True)
    assert filtered == [
        "beginning",
        "god's",
        "word",
        "clear",
        "true",
        "didn't",
        "fail",
        "heavens",
        "light",
    ]


def test_word_frequencies_manual_verification():
    # Manual token counts:
    # "light" -> 3 (50.0%), "good" -> 2 (33.3333%), "day" -> 1 (16.6667%)
    # Total tokens = 6, unique = 3
    verses = [
        "Light, light! Good day.",
        "Good light.",
    ]
    most = compute_word_frequencies(verses, exclude_stopwords=False, order="most", limit=10)
    assert most.total_tokens == 6
    assert most.unique_tokens == 3
    assert [(e.rank, e.word, e.count) for e in most.items] == [
        (1, "light", 3),
        (2, "good", 2),
        (3, "day", 1),
    ]
    assert most.items[0].percentage == 50.0
    assert most.items[1].percentage == round(2 / 6 * 100, 4)

    least_min2 = compute_word_frequencies(
        verses, exclude_stopwords=False, order="least", min_frequency=2, limit=10
    )
    assert least_min2.filtered_unique_tokens == 2
    assert [(e.rank, e.word, e.count) for e in least_min2.items] == [
        (2, "good", 2),
        (1, "light", 3),
    ]


def test_vocabulary_analysis_manual_verification():
    # Tokens: [alpha, beta, alpha, gamma, delta, alpha] -> total=6, unique=4
    # TTR = 4/6 = 0.666667, Root TTR = 4/sqrt(6)
    # Hapax: beta, gamma, delta -> 3, hapax_ratio = 3/4 = 0.75
    verses = ["Alpha beta alpha.", "Gamma delta alpha."]
    vocab = compute_vocabulary_analysis(verses, exclude_stopwords=False)
    assert vocab.total_words == 6
    assert vocab.unique_words == 4
    assert vocab.type_token_ratio == round(4 / 6, 6)
    assert vocab.root_ttr == round(4 / math.sqrt(6), 4)
    assert vocab.hapax_legomena_count == 3
    assert vocab.hapax_ratio == 0.75

    buckets = {b.label: (b.unique_words, b.total_occurrences) for b in vocab.distribution_buckets}
    assert buckets["1 (hapax)"] == (3, 3)
    assert buckets["2-5"] == (1, 3)


def test_passage_statistics_and_book_comparison_manual():
    books = [
        (1, "GEN", "Genesis", "OT", 1, 1),
        (2, "EXO", "Exodus", "OT", 2, 1),
    ]
    verses = [
        (1, "In the beginning God."),  # 4 words, len=21
        (1, "God saw light."),          # 3 words, len=14
        (2, "Moses spoke."),            # 2 words, len=12
    ]
    entries, dist = compute_book_statistics(books, verses, exclude_stopwords=False)
    gen, exo = entries
    assert gen.verse_count == 2
    assert gen.total_words == 7
    assert gen.unique_words == 6  # in, the, beginning, god, saw, light
    assert gen.avg_words_per_verse == 3.5
    assert gen.min_words_per_verse == 3
    assert gen.max_words_per_verse == 4
    assert gen.avg_verse_char_length == 17.5

    assert exo.verse_count == 1
    assert exo.total_words == 2
    assert dist.count == 2
    assert dist.min == 2.0
    assert dist.max == 7.0
    assert dist.mean == 4.5

    chapters = [(10, 1, "GEN", "Genesis", 1, "1")]
    chap_entries, chap_dist = compute_chapter_statistics(
        chapters, [(10, "In the beginning God."), (10, "God saw light.")]
    )
    assert len(chap_entries) == 1
    assert chap_entries[0].total_words == 7
    assert chap_entries[0].avg_words_per_verse == 3.5
    assert chap_dist.mean == 7.0

    comp = compare_books(
        [(1, "GEN", "Genesis", "OT", 1), (2, "EXO", "Exodus", "OT", 1)],
        {"GEN": ["Alpha beta gamma."], "EXO": ["Beta gamma delta."]},
        exclude_stopwords=False,
        top_n_words=5,
    )
    assert len(comp.books) == 2
    ov = comp.pairwise_overlaps[0]
    assert ov.shared_unique_words == 2  # beta, gamma
    assert ov.union_unique_words == 4   # alpha, beta, gamma, delta
    assert ov.jaccard_similarity == 0.5
    assert comp.common_vocabulary_count == 2


def test_phrase_analysis_word_boundaries_and_multi_match():
    candidates = [
        (1, 1, "GEN", "Genesis", 1, 1, "1", 1, "Lawful and law, yes law!", "Lawful and law, yes law!"),
        (2, 1, "GEN", "Genesis", 1, 2, "2", 2, "In the beginning, God’s word.", "In the beginning, God’s word."),
    ]

    # Single word must not match 'Lawful'
    law_res = analyze_phrase_matches("law", candidates)
    assert law_res.total_occurrences == 2
    assert law_res.matching_verses_count == 1
    assert law_res.matches[0].match_count == 2

    # Multi-word phrase with curly apostrophe normalization
    phrase_res = analyze_phrase_matches("God's word", candidates)
    assert phrase_res.total_occurrences == 1
    assert phrase_res.matching_verses_count == 1
    assert phrase_res.matches[0].verse_label == "2"

    # Empty result
    none_res = analyze_phrase_matches("nonexistent phrase", candidates)
    assert none_res.total_occurrences == 0
    assert none_res.matching_verses_count == 0
    assert none_res.matches == []
