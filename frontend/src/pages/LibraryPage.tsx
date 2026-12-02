import { CheckCircle2, ExternalLink, ShieldCheck } from "lucide-react";
import { apiClient } from "../services/api";
import { useAsyncData } from "../hooks/useAsyncData";
import { ErrorBanner } from "../components/common/ErrorBanner";
import { Skeleton } from "../components/common/Skeleton";
import type { NavSectionId } from "../components/layout/navItems";
import { formatNumber, formatShortDate } from "../utils/format";

interface LibraryPageProps {
  selectedEdition: string;
  onSelectEdition: (code: string) => void;
  onNavigate: (section: NavSectionId) => void;
}

export function LibraryPage({
  selectedEdition,
  onSelectEdition,
  onNavigate,
}: LibraryPageProps) {
  const editionsState = useAsyncData(
    (signal) => apiClient.getEditions({ limit: 50 }, signal),
    []
  );

  const editions = editionsState.data?.items ?? [];

  return (
    <div className="space-y-6">
      <section className="border border-lab-border bg-lab-surface rounded-md p-5 space-y-1.5">
        <h2 className="text-lg font-serif font-semibold text-lab-text">
          Imported Editions &amp; Dataset Provenance
        </h2>
        <p className="text-xs sm:text-sm text-lab-muted">
          Every translation loaded into BibliaX preserves its exact source origin,
          licensing terms, SHA-256 checksum, and versification identifier.
        </p>
      </section>

      {editionsState.error && (
        <ErrorBanner
          title="Could not load editions library"
          message={editionsState.error}
          onRetry={editionsState.reload}
        />
      )}

      {editionsState.loading && editions.length === 0 ? (
        <div className="space-y-4">
          <Skeleton className="h-44 w-full" />
        </div>
      ) : editions.length === 0 ? (
        <div className="border border-lab-border bg-lab-surface rounded-md p-8 text-center text-sm text-lab-muted">
          No Bible editions are currently imported in the database.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4">
          {editions.map((ed) => {
            const isSelected = ed.code === selectedEdition;
            return (
              <article
                key={ed.id}
                className={`border rounded-md p-5 space-y-4 transition-colors ${
                  isSelected
                    ? "border-lab-gold/60 bg-lab-surface"
                    : "border-lab-border bg-lab-surface"
                }`}
              >
                <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs px-2 py-0.5 rounded bg-lab-gold-soft text-lab-gold border border-lab-gold/40">
                        {ed.code}
                      </span>
                      <span className="font-mono text-xs text-lab-muted">
                        {ed.language.toUpperCase()}
                        {ed.dialect ? ` · ${ed.dialect}` : ""}
                      </span>
                      <span className="inline-flex items-center gap-1 text-xs text-emerald-400">
                        <ShieldCheck className="h-3.5 w-3.5" />
                        {ed.license_type}
                      </span>
                    </div>
                    <h3 className="text-lg font-serif font-semibold text-lab-text">
                      {ed.name}
                    </h3>
                    <p className="text-xs text-lab-muted">
                      Source ID: <span className="font-mono">{ed.source_id}</span> ·
                      Versification: <span className="font-mono">{ed.versification}</span>
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => onSelectEdition(ed.code)}
                      className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded border transition-colors ${
                        isSelected
                          ? "border-lab-gold bg-lab-gold-soft text-lab-text"
                          : "border-lab-border bg-lab-bg hover:border-lab-gold/50 text-lab-text"
                      }`}
                    >
                      <CheckCircle2 className="h-3.5 w-3.5 text-lab-gold" />
                      {isSelected ? "Active Edition" : "Set Active"}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        onSelectEdition(ed.code);
                        onNavigate("explorer");
                      }}
                      className="px-3 py-1.5 text-xs font-medium rounded border border-lab-border bg-lab-bg hover:border-lab-gold/50 text-lab-text transition-colors"
                    >
                      Open in Explorer
                    </button>
                  </div>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-3 border-t border-lab-border text-xs">
                  <div>
                    <span className="text-lab-muted block">Books</span>
                    <span className="font-mono text-lab-text font-medium">
                      {formatNumber(ed.book_count)}
                    </span>
                  </div>
                  <div>
                    <span className="text-lab-muted block">Verses</span>
                    <span className="font-mono text-lab-text font-medium">
                      {formatNumber(ed.verse_count)}
                    </span>
                  </div>
                  <div>
                    <span className="text-lab-muted block">Imported</span>
                    <span className="font-mono text-lab-text">
                      {formatShortDate(ed.imported_at)}
                    </span>
                  </div>
                  <div>
                    <span className="text-lab-muted block">Origin</span>
                    <a
                      href={ed.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-lab-gold hover:underline font-mono"
                    >
                      {ed.source_name}
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>
                </div>

                {ed.license_notes && (
                  <p className="text-xs text-lab-muted bg-lab-bg border border-lab-border rounded px-3 py-2">
                    {ed.license_notes}
                  </p>
                )}

                <div className="text-[11px] font-mono text-lab-muted truncate">
                  SHA-256: {ed.source_checksum}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
