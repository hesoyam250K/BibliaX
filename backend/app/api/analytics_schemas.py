from typing import Literal
from pydantic import BaseModel, ConfigDict


class WordFrequencyItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    rank: int
    word: str
    count: int
    percentage: float


class AnalyticsOverviewResponse(BaseModel):
    edition_code: str
    edition_name: str
    license_type: str
    book_count: int
    chapter_count: int
    verse_count: int
    section_book_counts: dict[str, int]
    total_words: int
    unique_words: int
    type_token_ratio: float
    avg_words_per_verse: float
    avg_verse_char_length: float
    exclude_stopwords: bool
    tokenization_method: str
    top_words: list[WordFrequencyItem]


class WordFrequencyResponse(BaseModel):
    edition_code: str
    book_code: str | None
    chapter: int | None
    exclude_stopwords: bool
    order: Literal["most", "least"]
    min_frequency: int
    total_tokens: int
    unique_tokens: int
    total: int
    limit: int
    offset: int
    tokenization_method: str
    items: list[WordFrequencyItem]


class FrequencyBucketSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    label: str
    min_count: int
    max_count: int | None
    unique_words: int
    total_occurrences: int


class VocabularyResponse(BaseModel):
    edition_code: str
    book_code: str | None
    chapter: int | None
    exclude_stopwords: bool
    tokenization_method: str
    total_words: int
    unique_words: int
    type_token_ratio: float
    root_ttr: float
    hapax_legomena_count: int
    hapax_ratio: float
    mean_word_length: float
    median_word_frequency: float
    distribution_buckets: list[FrequencyBucketSchema]


class DistributionSummarySchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    count: int
    mean: float
    std: float
    min: float
    p25: float
    median: float
    p75: float
    p90: float
    max: float


class BookStatisticsItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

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


class BookStatisticsListResponse(BaseModel):
    edition_code: str
    section: str | None
    exclude_stopwords: bool
    word_count_distribution: DistributionSummarySchema
    total: int
    limit: int
    offset: int
    items: list[BookStatisticsItem]


class ChapterStatisticsItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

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


class ChapterStatisticsListResponse(BaseModel):
    edition_code: str
    book_code: str | None
    exclude_stopwords: bool
    word_count_distribution: DistributionSummarySchema
    total: int
    limit: int
    offset: int
    items: list[ChapterStatisticsItem]


class BookComparisonProfileSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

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
    top_words: list[WordFrequencyItem]


class PairwiseBookOverlapSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    book_a: str
    book_b: str
    shared_unique_words: int
    union_unique_words: int
    jaccard_similarity: float
    dice_coefficient: float
    top_shared_words: list[str]


class BookComparisonResponse(BaseModel):
    edition_code: str
    exclude_stopwords: bool
    tokenization_method: str
    books: list[BookComparisonProfileSchema]
    pairwise_overlaps: list[PairwiseBookOverlapSchema]
    common_vocabulary_count: int
    common_vocabulary_sample: list[str]


class PhraseMatchItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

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


class PhraseAnalysisResponse(BaseModel):
    edition_code: str
    book_code: str | None
    chapter: int | None
    query_phrase: str
    normalized_tokens: list[str]
    total_occurrences: int
    matching_verses_count: int
    limit: int
    offset: int
    items: list[PhraseMatchItem]
