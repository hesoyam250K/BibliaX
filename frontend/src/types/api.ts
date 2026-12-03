export type CanonSection = "OT" | "NT" | "DC";

export interface HealthResponse {
  status: "ok" | "degraded";
  database: "ok" | "unavailable";
  edition_count: number;
  detail: string | null;
}

export interface EditionSummary {
  id: number;
  code: string;
  source_id: string;
  name: string;
  language: string;
  dialect: string | null;
  source_name: string;
  source_url: string;
  source_checksum: string;
  license_type: string;
  license_notes: string | null;
  versification: string;
  imported_at: string;
  book_count: number;
  verse_count: number;
}

export interface EditionListResponse {
  items: EditionSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface ChapterSummary {
  id: number;
  chapter_number: number;
  chapter_label: string;
  superscription: string | null;
  verse_count: number;
}

export interface BookSummary {
  id: number;
  edition_id: number;
  edition_code: string;
  code: string;
  book_order: number;
  name: string;
  long_name: string | null;
  short_name: string | null;
  section: CanonSection | string;
  chapter_count: number;
  verse_count: number;
}

export interface BookListResponse {
  items: BookSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface BookDetailResponse extends BookSummary {
  chapters: ChapterSummary[];
}

export interface VerseMetadata {
  footnotes?: string[];
  cross_references?: string[];
  strongs_count?: number;
  omitted?: boolean;
}

export interface VerseItem {
  id: number;
  edition_id: number;
  edition_code: string;
  book_id: number;
  book_code: string;
  book_name: string;
  chapter_number: number;
  verse_number: number;
  verse_label: string;
  canonical_order: number;
  text_display: string;
  text_clean: string;
  metadata_json: VerseMetadata | null;
}

export interface VerseListResponse {
  items: VerseItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface WordFrequencyItem {
  rank: number;
  word: string;
  count: number;
  percentage: number;
}

export interface AnalyticsOverviewResponse {
  edition_code: string;
  edition_name: string;
  license_type: string;
  book_count: number;
  chapter_count: number;
  verse_count: number;
  section_book_counts: Record<string, number>;
  total_words: number;
  unique_words: number;
  type_token_ratio: number;
  avg_words_per_verse: number;
  avg_verse_char_length: number;
  exclude_stopwords: boolean;
  tokenization_method: string;
  top_words: WordFrequencyItem[];
}

export interface WordFrequencyResponse {
  edition_code: string;
  book_code: string | null;
  chapter: number | null;
  exclude_stopwords: boolean;
  order: "most" | "least";
  min_frequency: number;
  total_tokens: number;
  unique_tokens: number;
  total: number;
  limit: number;
  offset: number;
  tokenization_method: string;
  items: WordFrequencyItem[];
}

export interface FrequencyBucket {
  label: string;
  min_count: number;
  max_count: number | null;
  unique_words: number;
  total_occurrences: number;
}

export interface VocabularyResponse {
  edition_code: string;
  book_code: string | null;
  chapter: number | null;
  exclude_stopwords: boolean;
  tokenization_method: string;
  total_words: number;
  unique_words: number;
  type_token_ratio: number;
  root_ttr: number;
  hapax_legomena_count: number;
  hapax_ratio: number;
  mean_word_length: number;
  median_word_frequency: number;
  distribution_buckets: FrequencyBucket[];
}

export interface DistributionSummary {
  count: number;
  mean: number;
  std: number;
  min: number;
  p25: number;
  median: number;
  p75: number;
  p90: number;
  max: number;
}

export interface BookStatisticsItem {
  book_id: number;
  book_code: string;
  book_name: string;
  section: string;
  book_order: number;
  chapter_count: number;
  verse_count: number;
  non_empty_verse_count: number;
  total_words: number;
  unique_words: number;
  lexical_diversity_ttr: number;
  avg_words_per_verse: number;
  median_words_per_verse: number;
  std_words_per_verse: number;
  min_words_per_verse: number;
  max_words_per_verse: number;
  avg_verse_char_length: number;
}

export interface BookStatisticsListResponse {
  edition_code: string;
  section: string | null;
  exclude_stopwords: boolean;
  word_count_distribution: DistributionSummary;
  total: number;
  limit: number;
  offset: number;
  items: BookStatisticsItem[];
}

export interface ChapterStatisticsItem {
  chapter_id: number;
  book_id: number;
  book_code: string;
  book_name: string;
  chapter_number: number;
  chapter_label: string;
  verse_count: number;
  non_empty_verse_count: number;
  total_words: number;
  unique_words: number;
  lexical_diversity_ttr: number;
  avg_words_per_verse: number;
  avg_verse_char_length: number;
}

export interface ChapterStatisticsListResponse {
  edition_code: string;
  book_code: string | null;
  exclude_stopwords: boolean;
  word_count_distribution: DistributionSummary;
  total: number;
  limit: number;
  offset: number;
  items: ChapterStatisticsItem[];
}

export interface BookComparisonProfile {
  book_id: number;
  book_code: string;
  book_name: string;
  section: string;
  chapter_count: number;
  verse_count: number;
  total_words: number;
  unique_words: number;
  type_token_ratio: number;
  root_ttr: number;
  avg_words_per_verse: number;
  top_words: WordFrequencyItem[];
}

export interface PairwiseBookOverlap {
  book_a: string;
  book_b: string;
  shared_unique_words: number;
  union_unique_words: number;
  jaccard_similarity: number;
  dice_coefficient: number;
  top_shared_words: string[];
}

export interface BookComparisonResponse {
  edition_code: string;
  exclude_stopwords: boolean;
  tokenization_method: string;
  books: BookComparisonProfile[];
  pairwise_overlaps: PairwiseBookOverlap[];
  common_vocabulary_count: number;
  common_vocabulary_sample: string[];
}

export interface PhraseMatchItem {
  verse_id: number;
  book_id: number;
  book_code: string;
  book_name: string;
  chapter_number: number;
  verse_number: number;
  verse_label: string;
  canonical_order: number;
  match_count: number;
  text_display: string;
  text_clean: string;
}

export interface PhraseAnalysisResponse {
  edition_code: string;
  book_code: string | null;
  chapter: number | null;
  query_phrase: string;
  normalized_tokens: string[];
  total_occurrences: number;
  matching_verses_count: number;
  limit: number;
  offset: number;
  items: PhraseMatchItem[];
}

export type RetrievalMode = "hybrid" | "semantic" | "lexical";
export type MatchType = "reference" | RetrievalMode;

export interface RetrievedPassage {
  verse_id: number;
  edition_code: string;
  book_id: number;
  book_code: string;
  book_name: string;
  chapter_number: number;
  verse_number: number;
  verse_label: string;
  canonical_order: number;
  text_display: string;
  text_clean: string;
  semantic_score: number | null;
  lexical_score: number | null;
  combined_score: number;
  match_type: MatchType;
  citation: string;
}

export interface SemanticSearchResponse {
  query: string;
  edition_code: string;
  book_code: string | null;
  chapter: number | null;
  mode: RetrievalMode;
  total: number;
  items: RetrievedPassage[];
}

export interface EmbeddingStatusResponse {
  edition_code: string;
  model_name: string;
  dimension: number;
  total_verses: number;
  embeddable_verses: number;
  embedded_verses: number;
  coverage_percent: number;
}

export interface EmbeddingGenerateResponse {
  edition_code: string;
  model_name: string;
  dimension: number;
  total_verses: number;
  embeddable_verses: number;
  embedded_new: number;
  updated_existing: number;
  skipped_existing: number;
  skipped_empty: number;
  duration_seconds: number;
}

export interface AiHealthResponse {
  provider: string;
  base_url: string;
  model: string;
  available: boolean;
  model_installed: boolean;
  available_models: string[];
  detail: string | null;
}

export interface AiAskResponse {
  question: string;
  edition_code: string;
  answer: string;
  evidence: RetrievedPassage[];
  citations: RetrievedPassage[];
  unverified_citations: string[];
  analytics_context: string | null;
  insufficient_evidence: boolean;
  provider: string;
  model: string;
}

export interface PassageTarget {
  editionCode?: string;
  bookCode: string;
  chapter: number;
  verseLabel?: string;
}
