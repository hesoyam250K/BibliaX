import { useState } from "react";
import {
  ArrowRight,
  BarChart3,
  BookOpen,
  FileText,
  Hash,
  Layers,
  Library,
  Sparkles,
} from "lucide-react";
import { apiClient } from "../services/api";
import { useAsyncData } from "../hooks/useAsyncData";
import type { NavSectionId } from "../components/layout/navItems";
import { MetricCard } from "../components/common/MetricCard";
import { MetricCardSkeleton, Skeleton } from "../components/common/Skeleton";
import { ErrorBanner } from "../components/common/ErrorBanner";
import { BookWordChart } from "../components/charts/BookWordChart";
import { formatDecimal, formatNumber, formatPercent } from "../utils/format";

interface OverviewPageProps {
  editionCode: string;
  onNavigate: (section: NavSectionId) => void;
}

export function OverviewPage({ editionCode, onNavigate }: OverviewPageProps) {
  const [excludeStopwords, setExcludeStopwords] = useState(true);
  const [chartMetric, setChartMetric] = useState<"total_words" | "verse_count">(
    "total_words"
  );

  const overviewState = useAsyncData(
    (signal) =>
      apiClient.getAnalyticsOverview(
        { edition: editionCode, exclude_stopwords: excludeStopwords, top_n: 10 },
        signal
      ),
    [editionCode, excludeStopwords]
  );

  const booksState = useAsyncData(
    (signal) =>
      apiClient.getBookStatistics({ edition: editionCode, limit: 150 }, signal),
    [editionCode]
  );

  const overview = overviewState.data;
  const bookItems = booksState.data?.items ?? [];

  const topChartBooks = [...bookItems]
    .sort((a, b) => b[chartMetric] - a[chartMetric])
    .slice(0, 15);

  const longestBook =
    bookItems.length > 0
      ? [...bookItems].sort((a, b) => b.total_words - a.total_words)[0]
      : null;
  const shortestBook =
    bookItems.length > 0
      ? [...bookItems].sort((a, b) => a.total_words - b.total_words)[0]
      : null;

  return (
    <div className="space-y-6">
      {/* Laboratory Hero Header */}
      <section className="border border-lab-border bg-lab-surface rounded-md p-5 sm:p-6 flex flex-col lg:flex-row lg:items-center justify-between gap-5">
        <div className="space-y-2 max-w-2xl">
          <div className="inline-flex items-center gap-2 text-[11px] uppercase tracking-widest text-lab-gold font-mono">
            <span>Computational Text Laboratory</span>
            <span>·</span>
            <span>{overview ? overview.edition_code : editionCode}</span>
          </div>
          <h2 className="text-xl sm:text-2xl font-serif font-semibold text-lab-text">
            Biblical Corpus Overview &amp; Quantitative Workspace
          </h2>
          <p className="text-sm text-lab-muted leading-relaxed">
            BibliaX provides deterministic text analysis, concordance exploration, and
            structural metrics over versioned biblical corpora. Every figure below is
            computed directly from the active PostgreSQL edition.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <button
            type="button"
            onClick={() => onNavigate("explorer")}
            className="inline-flex items-center gap-2 px-3.5 py-2 text-xs font-medium rounded border border-lab-gold/60 bg-lab-gold-soft text-lab-text hover:bg-lab-gold/20 transition-colors"
          >
            <BookOpen className="h-3.5 w-3.5 text-lab-gold" />
            Open Bible Explorer
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => onNavigate("analytics")}
            className="inline-flex items-center gap-2 px-3.5 py-2 text-xs font-medium rounded border border-lab-border bg-lab-bg hover:border-lab-gold/50 text-lab-text transition-colors"
          >
            <BarChart3 className="h-3.5 w-3.5 text-lab-gold" />
            Analytics Lab
          </button>
          <button
            type="button"
            onClick={() => onNavigate("library")}
            className="inline-flex items-center gap-2 px-3.5 py-2 text-xs font-medium rounded border border-lab-border bg-lab-bg hover:border-lab-gold/50 text-lab-text transition-colors"
          >
            <Library className="h-3.5 w-3.5 text-lab-gold" />
            Library
          </button>
        </div>
      </section>

      {overviewState.error && (
        <ErrorBanner
          title="Could not load edition overview"
          message={overviewState.error}
          onRetry={overviewState.reload}
        />
      )}

      {/* Primary KPI Grid */}
      <section aria-label="Corpus metrics" className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {overviewState.loading && !overview ? (
          Array.from({ length: 4 }).map((_, i) => <MetricCardSkeleton key={i} />)
        ) : overview ? (
          <>
            <MetricCard
              label="Active Edition"
              value={overview.edition_code}
              sublabel={`${overview.edition_name} (${overview.license_type})`}
              icon={<Layers className="h-4 w-4" />}
            />
            <MetricCard
              label="Canonical Structure"
              value={formatNumber(overview.book_count)}
              sublabel={`${formatNumber(overview.chapter_count)} chapters · ${formatNumber(overview.verse_count)} verses`}
              icon={<BookOpen className="h-4 w-4" />}
            />
            <MetricCard
              label={excludeStopwords ? "Content Tokens" : "Total Word Tokens"}
              value={formatNumber(overview.total_words)}
              sublabel={`${formatDecimal(overview.avg_words_per_verse, 2)} avg words / verse`}
              icon={<FileText className="h-4 w-4" />}
            />
            <MetricCard
              label="Unique Vocabulary"
              value={formatNumber(overview.unique_words)}
              sublabel={`TTR ${overview.type_token_ratio.toFixed(4)} · ${formatDecimal(overview.avg_verse_char_length, 1)} chars/verse`}
              icon={<Hash className="h-4 w-4" />}
            />
          </>
        ) : null}
      </section>

      {/* Main Chart + Top Words */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Book-Level Statistics Chart */}
        <section className="lg:col-span-2 border border-lab-border bg-lab-surface rounded-md p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-semibold text-lab-text">
                Largest Books in {editionCode}
              </h3>
              <p className="text-xs text-lab-muted mt-0.5">
                Top 15 books ranked by{" "}
                {chartMetric === "total_words" ? "word token count" : "verse count"}
              </p>
            </div>

            <div className="inline-flex rounded border border-lab-border overflow-hidden text-xs">
              <button
                type="button"
                onClick={() => setChartMetric("total_words")}
                className={`px-2.5 py-1 transition-colors ${
                  chartMetric === "total_words"
                    ? "bg-lab-gold-soft text-lab-text font-medium"
                    : "text-lab-muted hover:text-lab-text"
                }`}
              >
                Word Count
              </button>
              <button
                type="button"
                onClick={() => setChartMetric("verse_count")}
                className={`px-2.5 py-1 border-l border-lab-border transition-colors ${
                  chartMetric === "verse_count"
                    ? "bg-lab-gold-soft text-lab-text font-medium"
                    : "text-lab-muted hover:text-lab-text"
                }`}
              >
                Verse Count
              </button>
            </div>
          </div>

          {booksState.error ? (
            <ErrorBanner message={booksState.error} onRetry={booksState.reload} />
          ) : booksState.loading && !booksState.data ? (
            <Skeleton className="h-72 w-full" />
          ) : (
            <BookWordChart books={topChartBooks} metric={chartMetric} height={300} />
          )}

          {longestBook && shortestBook && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 border-t border-lab-border text-xs">
              <div className="flex items-center justify-between bg-lab-bg border border-lab-border rounded px-3 py-2">
                <span className="text-lab-muted">Longest book (words)</span>
                <span className="font-mono text-lab-text">
                  {longestBook.book_name} ({formatNumber(longestBook.total_words)})
                </span>
              </div>
              <div className="flex items-center justify-between bg-lab-bg border border-lab-border rounded px-3 py-2">
                <span className="text-lab-muted">Shortest book (words)</span>
                <span className="font-mono text-lab-text">
                  {shortestBook.book_name} ({formatNumber(shortestBook.total_words)})
                </span>
              </div>
            </div>
          )}
        </section>

        {/* Top Tokens + Canon Breakdown */}
        <section className="border border-lab-border bg-lab-surface rounded-md p-5 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold text-lab-text">
                Frequent Terms
              </h3>
              <p className="text-xs text-lab-muted mt-0.5">
                Corpus-wide top occurrences
              </p>
            </div>
            <label className="inline-flex items-center gap-1.5 text-xs text-lab-muted cursor-pointer">
              <input
                type="checkbox"
                checked={excludeStopwords}
                onChange={(e) => setExcludeStopwords(e.target.checked)}
                className="accent-[var(--lab-gold)] rounded"
              />
              Hide stopwords
            </label>
          </div>

          {overviewState.loading && !overview ? (
            <div className="space-y-2.5">
              {Array.from({ length: 8 }).map((_, i) => (
                <Skeleton key={i} className="h-6 w-full" />
              ))}
            </div>
          ) : overview ? (
            <>
              <div className="divide-y divide-lab-border">
                {overview.top_words.slice(0, 8).map((item) => (
                  <div
                    key={item.word}
                    className="py-2 flex items-center justify-between text-xs"
                  >
                    <div className="flex items-center gap-2.5">
                      <span className="font-mono text-[11px] text-lab-muted w-5">
                        #{item.rank}
                      </span>
                      <span className="font-medium text-lab-text">{item.word}</span>
                    </div>
                    <div className="font-mono text-lab-muted">
                      <span className="text-lab-text">{formatNumber(item.count)}</span>{" "}
                      <span className="text-[11px]">
                        ({formatPercent(item.percentage, 2)})
                      </span>
                    </div>
                  </div>
                ))}
              </div>

              <div className="pt-3 border-t border-lab-border space-y-2">
                <div className="text-[11px] uppercase tracking-wider text-lab-muted font-medium">
                  Canon Sections
                </div>
                <div className="grid grid-cols-3 gap-2 text-center">
                  {(["OT", "DC", "NT"] as const).map((sec) => (
                    <div
                      key={sec}
                      className="border border-lab-border bg-lab-bg rounded py-2 px-2"
                    >
                      <div className="text-[10px] font-mono text-lab-gold">{sec}</div>
                      <div className="text-sm font-mono font-semibold text-lab-text mt-0.5">
                        {overview.section_book_counts[sec] ?? 0}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </>
          ) : null}
        </section>
      </div>

      {/* Upcoming Modules Notice (Honest Scope) */}
      <section className="border border-lab-border bg-lab-surface/60 rounded-md p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-lab-muted">
        <div className="flex items-start gap-2.5">
          <Sparkles className="h-4 w-4 text-lab-gold shrink-0 mt-0.5" />
          <p>
            All metrics above are generated deterministically by the M3 Python analytics
            engine. Graph relationship extraction (Connections) and RAG synthesis (AI
            Research) are staged for upcoming milestones.
          </p>
        </div>
        <button
          type="button"
          onClick={() => onNavigate("ai-research")}
          className="text-lab-gold hover:underline shrink-0 self-start sm:self-center font-medium"
        >
          View roadmap interfaces →
        </button>
      </section>
    </div>
  );
}
