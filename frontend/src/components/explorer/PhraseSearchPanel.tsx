import { useState, type FormEvent } from "react";
import { ArrowUpRight, Search, X } from "lucide-react";
import { apiClient, ApiError } from "../../services/api";
import type { PhraseAnalysisResponse } from "../../types/api";
import { formatNumber } from "../../utils/format";

interface PhraseSearchPanelProps {
  editionCode: string;
  activeBookCode: string | null;
  activeBookName: string | null;
  onJumpToReference: (bookCode: string, chapter: number, verseLabel: string) => void;
}

export function PhraseSearchPanel({
  editionCode,
  activeBookCode,
  activeBookName,
  onJumpToReference,
}: PhraseSearchPanelProps) {
  const [query, setQuery] = useState("");
  const [scope, setScope] = useState<"edition" | "book">("edition");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<PhraseAnalysisResponse | null>(null);

  const runSearch = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) return;

    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.analyzePhrases({
        q: trimmed,
        edition: editionCode,
        book_code: scope === "book" && activeBookCode ? activeBookCode : undefined,
        limit: 40,
      });
      setResults(data);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : "Unable to execute phrase search."
      );
    } finally {
      setLoading(false);
    }
  };

  const clearSearch = () => {
    setQuery("");
    setResults(null);
    setError(null);
  };

  return (
    <section className="border border-lab-border bg-lab-surface rounded-md p-4 space-y-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-xs uppercase tracking-wider font-semibold text-lab-text">
            Word &amp; Phrase Concordance
          </h3>
          <p className="text-xs text-lab-muted mt-0.5">
            Exact word-boundary matching via{" "}
            <span className="font-mono">/analytics/phrases</span>
          </p>
        </div>

        <div className="inline-flex rounded border border-lab-border overflow-hidden text-xs">
          <button
            type="button"
            onClick={() => setScope("edition")}
            className={`px-2.5 py-1 transition-colors ${
              scope === "edition"
                ? "bg-lab-gold-soft text-lab-text font-medium"
                : "text-lab-muted hover:text-lab-text"
            }`}
          >
            All {editionCode}
          </button>
          <button
            type="button"
            disabled={!activeBookCode}
            onClick={() => setScope("book")}
            className={`px-2.5 py-1 border-l border-lab-border transition-colors disabled:opacity-40 ${
              scope === "book"
                ? "bg-lab-gold-soft text-lab-text font-medium"
                : "text-lab-muted hover:text-lab-text"
            }`}
          >
            {activeBookName ?? "Book"}
          </button>
        </div>
      </div>

      <form onSubmit={runSearch} className="flex gap-2">
        <div className="relative flex-1">
          <Search className="h-3.5 w-3.5 text-lab-muted absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder='Search word or phrase (e.g. "in the beginning", "covenant")'
            aria-label="Search words or phrases"
            className="w-full bg-lab-bg border border-lab-border focus:border-lab-gold rounded pl-8 pr-8 py-1.5 text-sm text-lab-text placeholder:text-lab-muted/70 focus:outline-none"
          />
          {query && (
            <button
              type="button"
              onClick={clearSearch}
              aria-label="Clear search"
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-lab-muted hover:text-lab-text"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
        <button
          type="submit"
          disabled={loading || !query.trim()}
          className="px-4 py-1.5 text-xs font-medium rounded border border-lab-gold/60 bg-lab-gold-soft text-lab-text hover:bg-lab-gold/20 disabled:opacity-40 transition-colors shrink-0"
        >
          {loading ? "Searching..." : "Search"}
        </button>
      </form>

      {error && (
        <p className="text-xs text-red-400 border border-red-500/30 bg-red-500/5 px-3 py-2 rounded">
          {error}
        </p>
      )}

      {results && (
        <div className="space-y-2.5 pt-1">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-lab-muted border-b border-lab-border pb-2">
            <span>
              <strong className="text-lab-text font-mono">
                {formatNumber(results.total_occurrences)}
              </strong>{" "}
              {results.total_occurrences === 1 ? "occurrence" : "occurrences"} across{" "}
              <strong className="text-lab-text font-mono">
                {formatNumber(results.matching_verses_count)}
              </strong>{" "}
              {results.matching_verses_count === 1 ? "verse" : "verses"}
            </span>
            <span className="font-mono text-[11px]">
              tokens: [{results.normalized_tokens.join(", ")}]
            </span>
          </div>

          {results.items.length === 0 ? (
            <p className="text-xs text-lab-muted py-3 text-center">
              No exact matches found for &ldquo;{results.query_phrase}&rdquo; in this scope.
            </p>
          ) : (
            <div className="max-h-72 overflow-y-auto divide-y divide-lab-border pr-1">
              {results.items.map((m) => (
                <button
                  key={m.verse_id}
                  type="button"
                  onClick={() =>
                    onJumpToReference(m.book_code, m.chapter_number, m.verse_label)
                  }
                  className="w-full text-left py-2.5 px-2 hover:bg-lab-elevated/60 rounded transition-colors group"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-medium text-lab-gold">
                      {m.book_name} {m.chapter_number}:{m.verse_label}
                    </span>
                    <span className="inline-flex items-center gap-1 text-[11px] text-lab-muted group-hover:text-lab-text">
                      {m.match_count > 1 && (
                        <span className="font-mono">({m.match_count}x)</span>
                      )}
                      Jump
                      <ArrowUpRight className="h-3 w-3" />
                    </span>
                  </div>
                  <p className="font-serif text-sm text-lab-text/90 mt-1 line-clamp-2">
                    {m.text_clean}
                  </p>
                </button>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
