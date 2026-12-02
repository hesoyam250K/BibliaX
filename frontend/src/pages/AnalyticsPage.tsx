import { useEffect, useMemo, useState, type FormEvent } from "react";
import { Search } from "lucide-react";
import { apiClient, ApiError } from "../services/api";
import { useAsyncData } from "../hooks/useAsyncData";
import { ErrorBanner } from "../components/common/ErrorBanner";
import { MetricCard } from "../components/common/MetricCard";
import { MetricCardSkeleton, Skeleton } from "../components/common/Skeleton";
import { WordFrequencyChart } from "../components/charts/WordFrequencyChart";
import { VocabularyBucketChart } from "../components/charts/VocabularyBucketChart";
import { BookWordChart } from "../components/charts/BookWordChart";
import { ChapterLengthChart } from "../components/charts/ChapterLengthChart";
import type { PhraseAnalysisResponse } from "../types/api";
import { formatDecimal, formatNumber, formatPercent } from "../utils/format";

interface AnalyticsPageProps {
  editionCode: string;
}

type AnalyticsTab = "words" | "vocabulary" | "books" | "chapters" | "phrases";

const TABS: { id: AnalyticsTab; label: string }[] = [
  { id: "words", label: "Word Frequency" },
  { id: "vocabulary", label: "Vocabulary" },
  { id: "books", label: "Book Statistics" },
  { id: "chapters", label: "Chapter Statistics" },
  { id: "phrases", label: "Phrase Analysis" },
];

export function AnalyticsPage({ editionCode }: AnalyticsPageProps) {
  const [activeTab, setActiveTab] = useState<AnalyticsTab>("words");

  // Shared book list for selectors
  const booksListState = useAsyncData(
    (signal) => apiClient.getBooks({ edition: editionCode, limit: 150 }, signal),
    [editionCode]
  );
  const availableBooks = booksListState.data?.items ?? [];

  // --- Tab A: Word Frequency state ---
  const [wfBookCode, setWfBookCode] = useState<string>("");
  const [wfExcludeStopwords, setWfExcludeStopwords] = useState<boolean>(true);
  const [wfOrder, setWfOrder] = useState<"most" | "least">("most");
  const [wfMinFreq, setWfMinFreq] = useState<number>(1);
  const [wfFilter, setWfFilter] = useState<string>("");
  const [wfOffset, setWfOffset] = useState<number>(0);

  const wordFreqState = useAsyncData(
    (signal) =>
      apiClient.getWordFrequencies(
        {
          edition: editionCode,
          book_code: wfBookCode || undefined,
          exclude_stopwords: wfExcludeStopwords,
          order: wfOrder,
          min_frequency: wfMinFreq,
          limit: 40,
          offset: wfOffset,
        },
        signal
      ),
    [editionCode, wfBookCode, wfExcludeStopwords, wfOrder, wfMinFreq, wfOffset]
  );

  const filteredWordItems = useMemo(() => {
    const items = wordFreqState.data?.items ?? [];
    const q = wfFilter.trim().toLowerCase();
    if (!q) return items;
    return items.filter((item) => item.word.includes(q));
  }, [wordFreqState.data, wfFilter]);

  // --- Tab B: Vocabulary state ---
  const [vocBookCode, setVocBookCode] = useState<string>("");
  const [vocExcludeStopwords, setVocExcludeStopwords] = useState<boolean>(false);

  const vocabState = useAsyncData(
    (signal) =>
      activeTab === "vocabulary"
        ? apiClient.getVocabulary(
            {
              edition: editionCode,
              book_code: vocBookCode || undefined,
              exclude_stopwords: vocExcludeStopwords,
            },
            signal
          )
        : Promise.resolve(null),
    [activeTab, editionCode, vocBookCode, vocExcludeStopwords]
  );

  // --- Tab C: Book Statistics & Comparison state ---
  const [bookSection, setBookSection] = useState<"ALL" | "OT" | "NT" | "DC">("ALL");
  const [bookChartMetric, setBookChartMetric] = useState<
    "total_words" | "verse_count" | "avg_words_per_verse"
  >("total_words");
  const [bookSortBy, setBookSortBy] = useState<"order" | "words_desc" | "words_asc">(
    "words_desc"
  );
  const [compareCodes, setCompareCodes] = useState<string[]>(["GEN", "PSA", "JHN", "ROM"]);

  const bookStatsState = useAsyncData(
    (signal) =>
      activeTab === "books"
        ? apiClient.getBookStatistics(
            {
              edition: editionCode,
              section: bookSection === "ALL" ? undefined : bookSection,
              limit: 150,
            },
            signal
          )
        : Promise.resolve(null),
    [activeTab, editionCode, bookSection]
  );

  const validCompareCodes = useMemo(() => {
    if (availableBooks.length === 0) return compareCodes;
    const validSet = new Set(availableBooks.map((b) => b.code));
    const kept = compareCodes.filter((c) => validSet.has(c));
    if (kept.length >= 2) return kept;
    return availableBooks.slice(0, 2).map((b) => b.code);
  }, [availableBooks, compareCodes]);

  const compareState = useAsyncData(
    (signal) =>
      activeTab === "books" && validCompareCodes.length >= 2
        ? apiClient.compareBooks(
            {
              edition: editionCode,
              books: validCompareCodes,
              exclude_stopwords: true,
              top_n_words: 5,
            },
            signal
          )
        : Promise.resolve(null),
    [activeTab, editionCode, validCompareCodes.join(",")]
  );

  const sortedBooksForTable = useMemo(() => {
    const items = [...(bookStatsState.data?.items ?? [])];
    if (bookSortBy === "words_desc") {
      items.sort((a, b) => b.total_words - a.total_words);
    } else if (bookSortBy === "words_asc") {
      items.sort((a, b) => a.total_words - b.total_words);
    }
    return items;
  }, [bookStatsState.data, bookSortBy]);

  // --- Tab D: Chapter Statistics state ---
  const [chapBookCode, setChapBookCode] = useState<string>("PSA");
  const [chapMetric, setChapMetric] = useState<
    "total_words" | "verse_count" | "avg_words_per_verse"
  >("total_words");

  useEffect(() => {
    if (availableBooks.length > 0 && !availableBooks.some((b) => b.code === chapBookCode)) {
      setChapBookCode(availableBooks[0].code);
    }
  }, [availableBooks, chapBookCode]);

  const chapterStatsState = useAsyncData(
    (signal) =>
      activeTab === "chapters" && chapBookCode
        ? apiClient.getChapterStatistics(
            { edition: editionCode, book_code: chapBookCode, limit: 200 },
            signal
          )
        : Promise.resolve(null),
    [activeTab, editionCode, chapBookCode]
  );

  // --- Tab E: Phrase Analysis state ---
  const [phraseInput, setPhraseInput] = useState<string>("in the beginning");
  const [phraseBookCode, setPhraseBookCode] = useState<string>("");
  const [phraseLoading, setPhraseLoading] = useState<boolean>(false);
  const [phraseError, setPhraseError] = useState<string | null>(null);
  const [phraseResult, setPhraseResult] = useState<PhraseAnalysisResponse | null>(null);
  const [phraseOffset, setPhraseOffset] = useState<number>(0);

  const runPhraseQuery = async (nextOffset = 0) => {
    const trimmed = phraseInput.trim();
    if (!trimmed) return;
    setPhraseLoading(true);
    setPhraseError(null);
    try {
      const res = await apiClient.analyzePhrases({
        q: trimmed,
        edition: editionCode,
        book_code: phraseBookCode || undefined,
        limit: 25,
        offset: nextOffset,
      });
      setPhraseResult(res);
      setPhraseOffset(nextOffset);
    } catch (err) {
      setPhraseError(
        err instanceof ApiError ? err.detail : "Failed to run phrase analysis."
      );
    } finally {
      setPhraseLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab === "phrases" && phraseResult === null && phraseInput.trim()) {
      void runPhraseQuery(0);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeTab, editionCode]);

  const handlePhraseSubmit = (e: FormEvent) => {
    e.preventDefault();
    void runPhraseQuery(0);
  };

  const toggleCompareBook = (code: string) => {
    setCompareCodes((prev) => {
      if (prev.includes(code)) {
        if (prev.length <= 2) return prev;
        return prev.filter((c) => c !== code);
      }
      if (prev.length >= 6) return prev;
      return [...prev, code];
    });
  };

  return (
    <div className="space-y-6">
      {/* Sub-navigation Tabs */}
      <div className="border-b border-lab-border flex items-center gap-1 overflow-x-auto">
        {TABS.map((tab) => {
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`px-4 py-2.5 text-xs font-medium border-b-2 whitespace-nowrap transition-colors ${
                isActive
                  ? "border-lab-gold text-lab-text"
                  : "border-transparent text-lab-muted hover:text-lab-text"
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* TAB A: WORD FREQUENCY */}
      {activeTab === "words" && (
        <div className="space-y-5">
          <div className="border border-lab-border bg-lab-surface rounded-md p-4 flex flex-wrap items-end gap-4">
            <div className="space-y-1">
              <label htmlFor="wf-book" className="block text-[11px] uppercase tracking-wider text-lab-muted">
                Scope
              </label>
              <select
                id="wf-book"
                value={wfBookCode}
                onChange={(e) => {
                  setWfBookCode(e.target.value);
                  setWfOffset(0);
                }}
                className="bg-lab-bg border border-lab-border rounded px-2.5 py-1.5 text-xs text-lab-text"
              >
                <option value="">Entire {editionCode}</option>
                {availableBooks.map((b) => (
                  <option key={b.id} value={b.code}>
                    {b.name} ({b.code})
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1">
              <label htmlFor="wf-order" className="block text-[11px] uppercase tracking-wider text-lab-muted">
                Ranking Order
              </label>
              <select
                id="wf-order"
                value={wfOrder}
                onChange={(e) => {
                  setWfOrder(e.target.value as "most" | "least");
                  setWfOffset(0);
                }}
                className="bg-lab-bg border border-lab-border rounded px-2.5 py-1.5 text-xs text-lab-text"
              >
                <option value="most">Most Frequent</option>
                <option value="least">Least Frequent</option>
              </select>
            </div>

            <div className="space-y-1">
              <label htmlFor="wf-min" className="block text-[11px] uppercase tracking-wider text-lab-muted">
                Min Frequency
              </label>
              <input
                id="wf-min"
                type="number"
                min={1}
                value={wfMinFreq}
                onChange={(e) => {
                  setWfMinFreq(Math.max(1, Number(e.target.value) || 1));
                  setWfOffset(0);
                }}
                className="w-24 bg-lab-bg border border-lab-border rounded px-2.5 py-1.5 text-xs font-mono text-lab-text"
              />
            </div>

            <div className="space-y-1 flex-1 min-w-[160px]">
              <label htmlFor="wf-filter" className="block text-[11px] uppercase tracking-wider text-lab-muted">
                Filter Displayed Tokens
              </label>
              <input
                id="wf-filter"
                type="text"
                value={wfFilter}
                onChange={(e) => setWfFilter(e.target.value)}
                placeholder="Filter current page..."
                className="w-full bg-lab-bg border border-lab-border rounded px-2.5 py-1.5 text-xs text-lab-text"
              />
            </div>

            <label className="inline-flex items-center gap-2 text-xs text-lab-text pb-1.5 cursor-pointer">
              <input
                type="checkbox"
                checked={wfExcludeStopwords}
                onChange={(e) => {
                  setWfExcludeStopwords(e.target.checked);
                  setWfOffset(0);
                }}
                className="accent-[var(--lab-gold)]"
              />
              Exclude stopwords
            </label>
          </div>

          {wordFreqState.error && (
            <ErrorBanner message={wordFreqState.error} onRetry={wordFreqState.reload} />
          )}

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <section className="border border-lab-border bg-lab-surface rounded-md p-5 space-y-3">
              <div className="flex items-center justify-between text-xs">
                <h3 className="font-semibold text-lab-text">
                  Frequency Chart (Top 15 in View)
                </h3>
                {wordFreqState.data && (
                  <span className="font-mono text-lab-muted">
                    {formatNumber(wordFreqState.data.total_tokens)} tokens
                  </span>
                )}
              </div>
              {wordFreqState.loading && !wordFreqState.data ? (
                <Skeleton className="h-80 w-full" />
              ) : (
                <WordFrequencyChart items={filteredWordItems.slice(0, 15)} height={360} />
              )}
            </section>

            <section className="border border-lab-border bg-lab-surface rounded-md p-5 space-y-3">
              <div className="flex items-center justify-between text-xs">
                <h3 className="font-semibold text-lab-text">Ranked Frequency Table</h3>
                {wordFreqState.data && (
                  <span className="font-mono text-lab-muted">
                    {formatNumber(wordFreqState.data.total)} matching unique words
                  </span>
                )}
              </div>

              {wordFreqState.loading && !wordFreqState.data ? (
                <div className="space-y-2">
                  {Array.from({ length: 10 }).map((_, i) => (
                    <Skeleton key={i} className="h-7 w-full" />
                  ))}
                </div>
              ) : filteredWordItems.length === 0 ? (
                <p className="text-sm text-lab-muted py-8 text-center">
                  No words matched the active criteria.
                </p>
              ) : (
                <div className="max-h-80 overflow-y-auto border border-lab-border rounded">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-lab-elevated text-lab-muted uppercase font-mono text-[10px] sticky top-0">
                      <tr>
                        <th className="px-3 py-2">Rank</th>
                        <th className="px-3 py-2">Token</th>
                        <th className="px-3 py-2 text-right">Count</th>
                        <th className="px-3 py-2 text-right">Share</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-lab-border">
                      {filteredWordItems.map((row) => (
                        <tr key={`${row.rank}-${row.word}`} className="hover:bg-lab-elevated/40">
                          <td className="px-3 py-2 font-mono text-lab-muted">#{row.rank}</td>
                          <td className="px-3 py-2 font-medium text-lab-text">{row.word}</td>
                          <td className="px-3 py-2 font-mono text-right">
                            {formatNumber(row.count)}
                          </td>
                          <td className="px-3 py-2 font-mono text-right text-lab-muted">
                            {formatPercent(row.percentage, 3)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {wordFreqState.data && (
                <div className="flex items-center justify-between text-xs pt-1">
                  <button
                    type="button"
                    disabled={wfOffset === 0}
                    onClick={() => setWfOffset((o) => Math.max(0, o - 40))}
                    className="px-3 py-1 rounded border border-lab-border disabled:opacity-35"
                  >
                    Previous
                  </button>
                  <span className="font-mono text-lab-muted">
                    Offset {wfOffset}
                  </span>
                  <button
                    type="button"
                    disabled={wfOffset + 40 >= wordFreqState.data.total}
                    onClick={() => setWfOffset((o) => o + 40)}
                    className="px-3 py-1 rounded border border-lab-border disabled:opacity-35"
                  >
                    Next
                  </button>
                </div>
              )}
            </section>
          </div>
        </div>
      )}

      {/* TAB B: VOCABULARY ANALYSIS */}
      {activeTab === "vocabulary" && (
        <div className="space-y-5">
          <div className="border border-lab-border bg-lab-surface rounded-md p-4 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <label htmlFor="voc-book" className="text-xs text-lab-muted">
                Scope:
              </label>
              <select
                id="voc-book"
                value={vocBookCode}
                onChange={(e) => setVocBookCode(e.target.value)}
                className="bg-lab-bg border border-lab-border rounded px-2.5 py-1.5 text-xs text-lab-text"
              >
                <option value="">Entire {editionCode}</option>
                {availableBooks.map((b) => (
                  <option key={b.id} value={b.code}>
                    {b.name} ({b.code})
                  </option>
                ))}
              </select>
            </div>
            <label className="inline-flex items-center gap-2 text-xs text-lab-text cursor-pointer">
              <input
                type="checkbox"
                checked={vocExcludeStopwords}
                onChange={(e) => setVocExcludeStopwords(e.target.checked)}
                className="accent-[var(--lab-gold)]"
              />
              Exclude stopwords
            </label>
          </div>

          {vocabState.error && (
            <ErrorBanner message={vocabState.error} onRetry={vocabState.reload} />
          )}

          {vocabState.loading && !vocabState.data ? (
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              {Array.from({ length: 4 }).map((_, i) => (
                <MetricCardSkeleton key={i} />
              ))}
            </div>
          ) : vocabState.data ? (
            <>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <MetricCard
                  label="Total Tokens"
                  value={formatNumber(vocabState.data.total_words)}
                  sublabel={`Mean length: ${formatDecimal(vocabState.data.mean_word_length, 2)} chars`}
                />
                <MetricCard
                  label="Unique Vocabulary"
                  value={formatNumber(vocabState.data.unique_words)}
                  sublabel={`Median frequency: ${vocabState.data.median_word_frequency}`}
                />
                <MetricCard
                  label="Type-Token Ratio (TTR)"
                  value={vocabState.data.type_token_ratio.toFixed(5)}
                  sublabel={`Root TTR (Guiraud): ${vocabState.data.root_ttr.toFixed(2)}`}
                />
                <MetricCard
                  label="Hapax Legomena"
                  value={formatNumber(vocabState.data.hapax_legomena_count)}
                  sublabel={`${formatPercent(vocabState.data.hapax_ratio * 100, 2)} of unique words`}
                />
              </div>

              <div className="border border-lab-border bg-lab-surface rounded-md p-5 space-y-4">
                <div>
                  <h3 className="text-sm font-semibold text-lab-text">
                    Frequency-of-Frequencies Distribution
                  </h3>
                  <p className="text-xs text-lab-muted mt-0.5">
                    Unique vocabulary vs. total occurrences grouped by repetition band
                  </p>
                </div>
                <VocabularyBucketChart buckets={vocabState.data.distribution_buckets} height={300} />
                <p className="text-[11px] text-lab-muted border-t border-lab-border pt-3">
                  <strong className="text-lab-text">Tokenisation:</strong>{" "}
                  {vocabState.data.tokenization_method}
                </p>
              </div>
            </>
          ) : null}
        </div>
      )}

      {/* TAB C: BOOK STATISTICS & COMPARISON */}
      {activeTab === "books" && (
        <div className="space-y-6">
          <div className="border border-lab-border bg-lab-surface rounded-md p-4 flex flex-wrap items-center justify-between gap-4">
            <div className="flex flex-wrap items-center gap-3">
              <div className="inline-flex rounded border border-lab-border overflow-hidden text-xs">
                {(["ALL", "OT", "NT", "DC"] as const).map((sec) => (
                  <button
                    key={sec}
                    type="button"
                    onClick={() => setBookSection(sec)}
                    className={`px-3 py-1.5 font-mono transition-colors ${
                      bookSection === sec
                        ? "bg-lab-gold-soft text-lab-text font-medium"
                        : "text-lab-muted hover:text-lab-text"
                    }`}
                  >
                    {sec}
                  </button>
                ))}
              </div>

              <select
                aria-label="Book chart metric"
                value={bookChartMetric}
                onChange={(e) =>
                  setBookChartMetric(
                    e.target.value as "total_words" | "verse_count" | "avg_words_per_verse"
                  )
                }
                className="bg-lab-bg border border-lab-border rounded px-2.5 py-1.5 text-xs text-lab-text"
              >
                <option value="total_words">Chart: Total Words</option>
                <option value="verse_count">Chart: Verse Count</option>
                <option value="avg_words_per_verse">Chart: Avg Words / Verse</option>
              </select>
            </div>

            <select
              aria-label="Sort books table"
              value={bookSortBy}
              onChange={(e) =>
                setBookSortBy(e.target.value as "order" | "words_desc" | "words_asc")
              }
              className="bg-lab-bg border border-lab-border rounded px-2.5 py-1.5 text-xs text-lab-text"
            >
              <option value="words_desc">Sort: Longest First</option>
              <option value="words_asc">Sort: Shortest First</option>
              <option value="order">Sort: Canonical Order</option>
            </select>
          </div>

          {bookStatsState.error && (
            <ErrorBanner message={bookStatsState.error} onRetry={bookStatsState.reload} />
          )}

          {bookStatsState.loading && !bookStatsState.data ? (
            <Skeleton className="h-72 w-full" />
          ) : bookStatsState.data ? (
            <>
              <div className="border border-lab-border bg-lab-surface rounded-md p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <h3 className="text-sm font-semibold text-lab-text">
                    Top 20 Books ({bookSection})
                  </h3>
                  <span className="font-mono text-lab-muted">
                    Mean {formatNumber(Math.round(bookStatsState.data.word_count_distribution.mean))} words · Median{" "}
                    {formatNumber(Math.round(bookStatsState.data.word_count_distribution.median))}
                  </span>
                </div>
                <BookWordChart
                  books={[...bookStatsState.data.items]
                    .sort((a, b) => b[bookChartMetric] - a[bookChartMetric])
                    .slice(0, 20)}
                  metric={bookChartMetric}
                  height={300}
                />
              </div>

              {/* Book Table */}
              <div className="border border-lab-border bg-lab-surface rounded-md overflow-hidden">
                <div className="max-h-80 overflow-auto">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-lab-elevated text-lab-muted uppercase font-mono text-[10px] sticky top-0">
                      <tr>
                        <th className="px-3 py-2.5">Book</th>
                        <th className="px-3 py-2.5">Sec</th>
                        <th className="px-3 py-2.5 text-right">Chapters</th>
                        <th className="px-3 py-2.5 text-right">Verses</th>
                        <th className="px-3 py-2.5 text-right">Words</th>
                        <th className="px-3 py-2.5 text-right">Unique</th>
                        <th className="px-3 py-2.5 text-right">Avg W/V</th>
                        <th className="px-3 py-2.5 text-right">TTR</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-lab-border">
                      {sortedBooksForTable.map((b) => (
                        <tr key={b.book_id} className="hover:bg-lab-elevated/40">
                          <td className="px-3 py-2 font-medium text-lab-text">
                            {b.book_name}{" "}
                            <span className="font-mono text-[10px] text-lab-muted">
                              {b.book_code}
                            </span>
                          </td>
                          <td className="px-3 py-2 font-mono text-lab-gold">{b.section}</td>
                          <td className="px-3 py-2 font-mono text-right">{b.chapter_count}</td>
                          <td className="px-3 py-2 font-mono text-right">
                            {formatNumber(b.verse_count)}
                          </td>
                          <td className="px-3 py-2 font-mono text-right">
                            {formatNumber(b.total_words)}
                          </td>
                          <td className="px-3 py-2 font-mono text-right">
                            {formatNumber(b.unique_words)}
                          </td>
                          <td className="px-3 py-2 font-mono text-right">
                            {b.avg_words_per_verse.toFixed(1)}
                          </td>
                          <td className="px-3 py-2 font-mono text-right text-lab-muted">
                            {b.lexical_diversity_ttr.toFixed(3)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Multi-Book Comparative Panel */}
              <section className="border border-lab-border bg-lab-surface rounded-md p-5 space-y-4">
                <div>
                  <h3 className="text-sm font-semibold text-lab-text">
                    Cross-Book Lexical Comparison &amp; Vocabulary Overlap
                  </h3>
                  <p className="text-xs text-lab-muted mt-0.5">
                    Select 2–6 books to compute shared non-stopword vocabulary via{" "}
                    <span className="font-mono">/analytics/books/compare</span>
                  </p>
                </div>

                <div className="flex flex-wrap gap-1.5 max-h-28 overflow-y-auto p-2 border border-lab-border bg-lab-bg rounded">
                  {availableBooks.map((b) => {
                    const selected = validCompareCodes.includes(b.code);
                    return (
                      <button
                        key={b.id}
                        type="button"
                        onClick={() => toggleCompareBook(b.code)}
                        className={`px-2 py-0.5 text-[11px] font-mono rounded border transition-colors ${
                          selected
                            ? "border-lab-gold bg-lab-gold-soft text-lab-text"
                            : "border-lab-border text-lab-muted hover:text-lab-text"
                        }`}
                      >
                        {b.code}
                      </button>
                    );
                  })}
                </div>

                {compareState.error && (
                  <ErrorBanner message={compareState.error} onRetry={compareState.reload} />
                )}

                {compareState.data && (
                  <div className="space-y-4">
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                      {compareState.data.books.map((bk) => (
                        <div
                          key={bk.book_id}
                          className="border border-lab-border bg-lab-bg rounded p-3.5 space-y-2"
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-medium text-sm text-lab-text">
                              {bk.book_name}
                            </span>
                            <span className="font-mono text-xs text-lab-gold">
                              {bk.book_code}
                            </span>
                          </div>
                          <div className="grid grid-cols-3 gap-2 text-[11px] font-mono">
                            <div>
                              <span className="text-lab-muted block">Words</span>
                              {formatNumber(bk.total_words)}
                            </div>
                            <div>
                              <span className="text-lab-muted block">Unique</span>
                              {formatNumber(bk.unique_words)}
                            </div>
                            <div>
                              <span className="text-lab-muted block">TTR</span>
                              {bk.type_token_ratio.toFixed(3)}
                            </div>
                          </div>
                          <div className="text-[11px] text-lab-muted pt-1 border-t border-lab-border">
                            Top:{" "}
                            {bk.top_words
                              .map((w) => `${w.word} (${w.count})`)
                              .join(", ")}
                          </div>
                        </div>
                      ))}
                    </div>

                    <div className="text-xs text-lab-muted">
                      Common vocabulary shared across all selected books:{" "}
                      <strong className="font-mono text-lab-text">
                        {formatNumber(compareState.data.common_vocabulary_count)}
                      </strong>{" "}
                      unique terms. Pairwise Jaccard:{" "}
                      {compareState.data.pairwise_overlaps
                        .map(
                          (ov) =>
                            `${ov.book_a}∩${ov.book_b}: ${(ov.jaccard_similarity * 100).toFixed(1)}% (${ov.shared_unique_words})`
                        )
                        .join(" · ")}
                    </div>
                  </div>
                )}
              </section>
            </>
          ) : null}
        </div>
      )}

      {/* TAB D: CHAPTER STATISTICS */}
      {activeTab === "chapters" && (
        <div className="space-y-5">
          <div className="border border-lab-border bg-lab-surface rounded-md p-4 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <label htmlFor="chap-book" className="text-xs text-lab-muted">
                Book:
              </label>
              <select
                id="chap-book"
                value={chapBookCode}
                onChange={(e) => setChapBookCode(e.target.value)}
                className="bg-lab-bg border border-lab-border rounded px-2.5 py-1.5 text-xs text-lab-text"
              >
                {availableBooks.map((b) => (
                  <option key={b.id} value={b.code}>
                    {b.name} ({b.code})
                  </option>
                ))}
              </select>
            </div>

            <select
              aria-label="Chapter chart metric"
              value={chapMetric}
              onChange={(e) =>
                setChapMetric(
                  e.target.value as "total_words" | "verse_count" | "avg_words_per_verse"
                )
              }
              className="bg-lab-bg border border-lab-border rounded px-2.5 py-1.5 text-xs text-lab-text"
            >
              <option value="total_words">Total Words</option>
              <option value="verse_count">Verse Count</option>
              <option value="avg_words_per_verse">Avg Words / Verse</option>
            </select>
          </div>

          {chapterStatsState.error && (
            <ErrorBanner
              message={chapterStatsState.error}
              onRetry={chapterStatsState.reload}
            />
          )}

          {chapterStatsState.loading && !chapterStatsState.data ? (
            <Skeleton className="h-72 w-full" />
          ) : chapterStatsState.data ? (
            <>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                <MetricCard
                  label="Chapters"
                  value={chapterStatsState.data.word_count_distribution.count}
                />
                <MetricCard
                  label="Mean Words / Chapter"
                  value={formatDecimal(chapterStatsState.data.word_count_distribution.mean, 1)}
                />
                <MetricCard
                  label="Median Words"
                  value={formatDecimal(chapterStatsState.data.word_count_distribution.median, 1)}
                />
                <MetricCard
                  label="Min – Max Words"
                  value={`${Math.round(chapterStatsState.data.word_count_distribution.min)} – ${formatNumber(Math.round(chapterStatsState.data.word_count_distribution.max))}`}
                />
              </div>

              <div className="border border-lab-border bg-lab-surface rounded-md p-5 space-y-3">
                <h3 className="text-sm font-semibold text-lab-text">
                  Chapter Length Distribution ({chapBookCode})
                </h3>
                <ChapterLengthChart
                  chapters={chapterStatsState.data.items}
                  metric={chapMetric}
                  height={290}
                />
              </div>

              <div className="border border-lab-border bg-lab-surface rounded-md overflow-hidden">
                <div className="max-h-72 overflow-auto">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-lab-elevated text-lab-muted uppercase font-mono text-[10px] sticky top-0">
                      <tr>
                        <th className="px-3 py-2">Chapter</th>
                        <th className="px-3 py-2 text-right">Verses</th>
                        <th className="px-3 py-2 text-right">Words</th>
                        <th className="px-3 py-2 text-right">Unique</th>
                        <th className="px-3 py-2 text-right">Avg W/V</th>
                        <th className="px-3 py-2 text-right">Avg Chars</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-lab-border">
                      {chapterStatsState.data.items.map((c) => (
                        <tr key={c.chapter_id} className="hover:bg-lab-elevated/40">
                          <td className="px-3 py-2 font-mono text-lab-text">
                            {c.book_name} {c.chapter_label}
                          </td>
                          <td className="px-3 py-2 font-mono text-right">{c.verse_count}</td>
                          <td className="px-3 py-2 font-mono text-right">
                            {formatNumber(c.total_words)}
                          </td>
                          <td className="px-3 py-2 font-mono text-right">
                            {formatNumber(c.unique_words)}
                          </td>
                          <td className="px-3 py-2 font-mono text-right">
                            {c.avg_words_per_verse.toFixed(1)}
                          </td>
                          <td className="px-3 py-2 font-mono text-right text-lab-muted">
                            {c.avg_verse_char_length.toFixed(1)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          ) : null}
        </div>
      )}

      {/* TAB E: PHRASE ANALYSIS */}
      {activeTab === "phrases" && (
        <div className="space-y-5">
          <form
            onSubmit={handlePhraseSubmit}
            className="border border-lab-border bg-lab-surface rounded-md p-4 flex flex-wrap items-end gap-3"
          >
            <div className="flex-1 min-w-[220px] space-y-1">
              <label htmlFor="phr-input" className="block text-[11px] uppercase tracking-wider text-lab-muted">
                Exact Word or Multi-Word Phrase
              </label>
              <div className="relative">
                <Search className="h-3.5 w-3.5 text-lab-muted absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  id="phr-input"
                  type="text"
                  value={phraseInput}
                  onChange={(e) => setPhraseInput(e.target.value)}
                  placeholder='e.g. "in the beginning", "son of david"'
                  className="w-full bg-lab-bg border border-lab-border focus:border-lab-gold rounded pl-8 pr-3 py-1.5 text-sm text-lab-text focus:outline-none"
                />
              </div>
            </div>

            <div className="space-y-1">
              <label htmlFor="phr-book" className="block text-[11px] uppercase tracking-wider text-lab-muted">
                Book Filter
              </label>
              <select
                id="phr-book"
                value={phraseBookCode}
                onChange={(e) => setPhraseBookCode(e.target.value)}
                className="bg-lab-bg border border-lab-border rounded px-2.5 py-1.5 text-xs text-lab-text"
              >
                <option value="">All Books</option>
                {availableBooks.map((b) => (
                  <option key={b.id} value={b.code}>
                    {b.name} ({b.code})
                  </option>
                ))}
              </select>
            </div>

            <button
              type="submit"
              disabled={phraseLoading || !phraseInput.trim()}
              className="px-4 py-1.5 text-xs font-medium rounded border border-lab-gold/60 bg-lab-gold-soft text-lab-text hover:bg-lab-gold/20 disabled:opacity-40 transition-colors"
            >
              {phraseLoading ? "Analyzing..." : "Analyze Phrase"}
            </button>
          </form>

          {phraseError && <ErrorBanner message={phraseError} />}

          {phraseResult && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <MetricCard
                  label="Total Occurrences"
                  value={formatNumber(phraseResult.total_occurrences)}
                />
                <MetricCard
                  label="Matching Verses"
                  value={formatNumber(phraseResult.matching_verses_count)}
                />
                <MetricCard
                  label="Normalized Tokens"
                  value={phraseResult.normalized_tokens.join(" · ")}
                />
              </div>

              <div className="border border-lab-border bg-lab-surface rounded-md divide-y divide-lab-border">
                {phraseResult.items.length === 0 ? (
                  <p className="p-6 text-center text-sm text-lab-muted">
                    No exact occurrences found for &ldquo;{phraseResult.query_phrase}&rdquo;.
                  </p>
                ) : (
                  phraseResult.items.map((m) => (
                    <div key={m.verse_id} className="p-4 space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-mono font-medium text-lab-gold">
                          {m.book_name} {m.chapter_number}:{m.verse_label}
                        </span>
                        <span className="font-mono text-lab-muted">
                          {m.match_count} {m.match_count === 1 ? "match" : "matches"}
                        </span>
                      </div>
                      <p className="font-serif text-base text-lab-text">
                        {m.text_display}
                      </p>
                    </div>
                  ))
                )}
              </div>

              {phraseResult.matching_verses_count > 25 && (
                <div className="flex items-center justify-between text-xs">
                  <button
                    type="button"
                    disabled={phraseOffset === 0 || phraseLoading}
                    onClick={() => void runPhraseQuery(Math.max(0, phraseOffset - 25))}
                    className="px-3 py-1.5 rounded border border-lab-border disabled:opacity-35"
                  >
                    Previous
                  </button>
                  <span className="font-mono text-lab-muted">
                    Showing {phraseOffset + 1}–
                    {Math.min(phraseOffset + 25, phraseResult.matching_verses_count)} of{" "}
                    {phraseResult.matching_verses_count}
                  </span>
                  <button
                    type="button"
                    disabled={
                      phraseOffset + 25 >= phraseResult.matching_verses_count || phraseLoading
                    }
                    onClick={() => void runPhraseQuery(phraseOffset + 25)}
                    className="px-3 py-1.5 rounded border border-lab-border disabled:opacity-35"
                  >
                    Next
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
