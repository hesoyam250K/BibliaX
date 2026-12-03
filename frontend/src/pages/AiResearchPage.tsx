import { useRef, useState, type FormEvent } from "react";
import {
  AlertTriangle,
  ArrowUpRight,
  BookMarked,
  Cpu,
  Database,
  RefreshCw,
  Search,
  Send,
  Sparkles,
  Square,
} from "lucide-react";
import { apiClient, ApiError } from "../services/api";
import { useAsyncData } from "../hooks/useAsyncData";
import type {
  PassageTarget,
  RetrievalMode,
  RetrievedPassage,
} from "../types/api";
import { formatNumber } from "../utils/format";

interface AiResearchPageProps {
  editionCode: string;
  onOpenPassage: (target: PassageTarget) => void;
}

interface ResearchTurn {
  id: string;
  question: string;
  mode: "rag" | "search-only";
  retrievalMode: RetrievalMode;
  status: "streaming" | "complete" | "error";
  answer: string;
  evidence: RetrievedPassage[];
  citations: string[];
  unverifiedCitations: string[];
  analyticsContext: string | null;
  insufficientEvidence: boolean;
  provider?: string;
  model?: string;
  errorDetail?: string | null;
}

const EXAMPLE_QUESTIONS = [
  "Which passages describe creation with light and darkness?",
  "What do the Psalms say about a shepherd and quiet waters?",
  "How many times does 'in the beginning' appear in WEB, and where?",
];

export function AiResearchPage({
  editionCode,
  onOpenPassage,
}: AiResearchPageProps) {
  const [questionInput, setQuestionInput] = useState("");
  const [assistantMode, setAssistantMode] = useState<"rag" | "search-only">("rag");
  const [retrievalMode, setRetrievalMode] = useState<RetrievalMode>("hybrid");
  const [bookFilter, setBookFilter] = useState("");
  const [turns, setTurns] = useState<ResearchTurn[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [indexingMessage, setIndexingMessage] = useState<string | null>(null);
  const [indexingBusy, setIndexingBusy] = useState(false);

  const abortRef = useRef<AbortController | null>(null);

  const aiHealthState = useAsyncData(
    (signal) => apiClient.getAiHealth(signal),
    []
  );
  const embedStatusState = useAsyncData(
    (signal) => apiClient.getEmbeddingsStatus(editionCode, signal),
    [editionCode]
  );
  const booksState = useAsyncData(
    (signal) => apiClient.getBooks({ edition: editionCode, limit: 150 }, signal),
    [editionCode]
  );

  const aiHealth = aiHealthState.data;
  const embedStatus = embedStatusState.data;
  const books = booksState.data?.items ?? [];

  const handleGenerateEmbeddings = async () => {
    setIndexingBusy(true);
    setIndexingMessage(null);
    try {
      const report = await apiClient.generateEmbeddings({
        edition: editionCode,
        batch_size: 128,
      });
      setIndexingMessage(
        `Indexed ${formatNumber(report.embedded_new)} new verses (${formatNumber(
          report.skipped_existing
        )} already embedded) in ${report.duration_seconds}s.`
      );
      embedStatusState.reload();
    } catch (err) {
      setIndexingMessage(
        err instanceof ApiError
          ? err.detail
          : "Failed to run embedding generation."
      );
    } finally {
      setIndexingBusy(false);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = questionInput.trim();
    if (!trimmed || submitting) return;

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    const turnId = `turn-${Date.now()}`;
    const initialTurn: ResearchTurn = {
      id: turnId,
      question: trimmed,
      mode: assistantMode,
      retrievalMode,
      status: "streaming",
      answer: "",
      evidence: [],
      citations: [],
      unverifiedCitations: [],
      analyticsContext: null,
      insufficientEvidence: false,
    };

    setTurns((prev) => [...prev, initialTurn]);
    setQuestionInput("");
    setSubmitting(true);

    const updateTurn = (updater: (t: ResearchTurn) => ResearchTurn) => {
      setTurns((prev) => prev.map((t) => (t.id === turnId ? updater(t) : t)));
    };

    if (assistantMode === "search-only") {
      try {
        const res = await apiClient.semanticSearch(
          {
            q: trimmed,
            edition: editionCode,
            book_code: bookFilter || undefined,
            mode: retrievalMode,
            limit: 10,
          },
          controller.signal
        );
        updateTurn((t) => ({
          ...t,
          status: "complete",
          evidence: res.items,
          insufficientEvidence: res.items.length === 0,
          answer:
            res.items.length === 0
              ? `No matching passages retrieved in ${editionCode}.`
              : `Retrieved ${res.total} ranked passages using ${res.mode} retrieval.`,
        }));
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") {
          updateTurn((t) => ({
            ...t,
            status: "complete",
            answer: t.answer || "Retrieval cancelled by researcher.",
          }));
        } else {
          updateTurn((t) => ({
            ...t,
            status: "error",
            errorDetail:
              err instanceof ApiError ? err.detail : "Retrieval failed.",
          }));
        }
      } finally {
        setSubmitting(false);
      }
      return;
    }

    try {
      await apiClient.streamAskAi(
        {
          question: trimmed,
          edition: editionCode,
          book_code: bookFilter || undefined,
          mode: retrievalMode,
          top_k: 8,
        },
        {
          onEvidence: (payload) => {
            updateTurn((t) => ({
              ...t,
              provider: payload.provider,
              model: payload.model,
              analyticsContext: payload.analytics_context,
              evidence: payload.evidence,
            }));
          },
          onToken: (text) => {
            updateTurn((t) => ({
              ...t,
              answer: t.answer + text,
            }));
          },
          onDone: (payload) => {
            updateTurn((t) => ({
              ...t,
              status: "complete",
              insufficientEvidence: payload.insufficient_evidence,
              citations: payload.citations,
              unverifiedCitations: payload.unverified_citations,
            }));
          },
          onError: (detail) => {
            updateTurn((t) => ({
              ...t,
              status: "error",
              errorDetail: detail,
            }));
          },
        },
        controller.signal
      );
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        updateTurn((t) => ({
          ...t,
          status: "complete",
          answer: t.answer
            ? `${t.answer}\n\n[Generation stopped by researcher.]`
            : "Generation stopped by researcher. Retrieved passages remain available below.",
        }));
      } else {
        updateTurn((t) => ({
          ...t,
          status: "error",
          errorDetail:
            err instanceof Error ? err.message : "Streaming request failed.",
        }));
      }
    } finally {
      setSubmitting(false);
    }
  };

  const renderPassageCard = (p: RetrievedPassage) => (
    <div
      key={p.verse_id}
      className="border border-lab-border bg-lab-bg rounded p-3 space-y-1.5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <button
          type="button"
          onClick={() =>
            onOpenPassage({
              editionCode: p.edition_code,
              bookCode: p.book_code,
              chapter: p.chapter_number,
              verseLabel: p.verse_label,
            })
          }
          className="inline-flex items-center gap-1 font-mono font-medium text-lab-gold hover:underline"
        >
          {p.citation}
          <ArrowUpRight className="h-3 w-3" />
        </button>

        <div className="flex items-center gap-2 font-mono text-[10px] text-lab-muted">
          <span className="px-1.5 py-0.5 rounded border border-lab-border bg-lab-surface uppercase">
            {p.match_type}
          </span>
          {p.semantic_score !== null && (
            <span>sim {p.semantic_score.toFixed(3)}</span>
          )}
          {p.lexical_score !== null && (
            <span>fts {p.lexical_score.toFixed(3)}</span>
          )}
        </div>
      </div>
      <p className="font-serif text-sm leading-relaxed text-lab-text">
        {p.text_display}
      </p>
    </div>
  );

  return (
    <div className="space-y-5 max-w-5xl mx-auto">
      {/* Live AI Provider & Embedding Status Bar */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="border border-lab-border bg-lab-surface rounded-md p-4 space-y-2">
          <div className="flex items-center justify-between text-xs">
            <div className="flex items-center gap-2 font-semibold text-lab-text">
              <Cpu className="h-4 w-4 text-lab-gold" />
              Model Provider
            </div>
            <button
              type="button"
              onClick={aiHealthState.reload}
              aria-label="Refresh AI provider health"
              className="text-lab-muted hover:text-lab-text"
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </button>
          </div>
          {aiHealth ? (
            <div className="space-y-1 text-xs">
              <div className="flex items-center gap-2 font-mono">
                <span
                  className={`h-2 w-2 rounded-full ${
                    aiHealth.available && aiHealth.model_installed
                      ? "bg-emerald-500"
                      : "bg-amber-500"
                  }`}
                />
                <span className="text-lab-text">
                  {aiHealth.provider} · {aiHealth.model}
                </span>
              </div>
              <p className="text-lab-muted">
                {aiHealth.detail
                  ? aiHealth.detail
                  : `Connected at ${aiHealth.base_url}`}
              </p>
            </div>
          ) : (
            <p className="text-xs text-lab-muted">
              {aiHealthState.error ?? "Checking Ollama provider status..."}
            </p>
          )}
        </div>

        <div className="border border-lab-border bg-lab-surface rounded-md p-4 space-y-2">
          <div className="flex items-center justify-between text-xs">
            <div className="flex items-center gap-2 font-semibold text-lab-text">
              <Database className="h-4 w-4 text-lab-gold" />
              Vector Index ({editionCode})
            </div>
            {embedStatus && embedStatus.coverage_percent < 100 && (
              <button
                type="button"
                disabled={indexingBusy}
                onClick={handleGenerateEmbeddings}
                className="px-2.5 py-1 text-[11px] font-medium rounded border border-lab-gold/60 bg-lab-gold-soft text-lab-text hover:bg-lab-gold/20 disabled:opacity-40"
              >
                {indexingBusy ? "Indexing..." : "Index Verses"}
              </button>
            )}
          </div>
          {embedStatus ? (
            <div className="space-y-1 text-xs">
              <div className="flex items-center justify-between font-mono text-lab-text">
                <span>
                  {formatNumber(embedStatus.embedded_verses)} /{" "}
                  {formatNumber(embedStatus.embeddable_verses)} verses
                </span>
                <span className="text-lab-gold">
                  {embedStatus.coverage_percent.toFixed(1)}%
                </span>
              </div>
              <p className="text-lab-muted font-mono text-[11px] truncate">
                {embedStatus.model_name} ({embedStatus.dimension}-dim pgvector)
              </p>
            </div>
          ) : (
            <p className="text-xs text-lab-muted">
              {embedStatusState.error ?? "Checking pgvector coverage..."}
            </p>
          )}
          {indexingMessage && (
            <p className="text-[11px] text-lab-gold">{indexingMessage}</p>
          )}
        </div>
      </div>

      {/* Chat & Evidence Workspace */}
      <section className="border border-lab-border bg-lab-surface rounded-md flex flex-col min-h-[500px]">
        {/* Toolbar */}
        <div className="px-5 py-3 border-b border-lab-border flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-lab-gold" />
            <span className="font-semibold text-lab-text">
              Grounded Research Assistant
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded border border-lab-border overflow-hidden">
              <button
                type="button"
                onClick={() => setAssistantMode("rag")}
                className={`px-2.5 py-1 transition-colors ${
                  assistantMode === "rag"
                    ? "bg-lab-gold-soft text-lab-text font-medium"
                    : "text-lab-muted hover:text-lab-text"
                }`}
              >
                AI + Evidence
              </button>
              <button
                type="button"
                onClick={() => setAssistantMode("search-only")}
                className={`px-2.5 py-1 border-l border-lab-border transition-colors ${
                  assistantMode === "search-only"
                    ? "bg-lab-gold-soft text-lab-text font-medium"
                    : "text-lab-muted hover:text-lab-text"
                }`}
              >
                Retrieval Only
              </button>
            </div>

            <select
              aria-label="Retrieval mode"
              value={retrievalMode}
              onChange={(e) => setRetrievalMode(e.target.value as RetrievalMode)}
              className="bg-lab-bg border border-lab-border rounded px-2 py-1 text-xs text-lab-text"
            >
              <option value="hybrid">Hybrid (Vector + FTS)</option>
              <option value="semantic">Semantic (pgvector)</option>
              <option value="lexical">Lexical (FTS)</option>
            </select>

            <select
              aria-label="Filter by book"
              value={bookFilter}
              onChange={(e) => setBookFilter(e.target.value)}
              className="bg-lab-bg border border-lab-border rounded px-2 py-1 text-xs text-lab-text max-w-[140px]"
            >
              <option value="">All {editionCode} Books</option>
              {books.map((b) => (
                <option key={b.id} value={b.code}>
                  {b.name} ({b.code})
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Conversation Area */}
        <div className="flex-1 p-5 space-y-6 overflow-y-auto">
          {turns.length === 0 ? (
            <div className="space-y-6 py-4">
              <div className="space-y-2 max-w-2xl">
                <h2 className="text-lg font-serif font-semibold text-lab-text">
                  Evidence-Grounded Biblical Research
                </h2>
                <p className="text-xs sm:text-sm text-lab-muted leading-relaxed">
                  Questions retrieve supporting passages from PostgreSQL (pgvector +
                  full-text search) before generating an objective textual synthesis.
                  Generated explanations are strictly separated from verbatim source
                  scripture.
                </p>
              </div>

              <div className="space-y-2">
                <div className="text-[11px] uppercase tracking-wider font-medium text-lab-muted">
                  Example Research Queries
                </div>
                <div className="grid grid-cols-1 gap-2">
                  {EXAMPLE_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => setQuestionInput(q)}
                      className="text-left text-xs sm:text-sm px-3.5 py-2.5 rounded border border-lab-border bg-lab-bg hover:border-lab-gold/60 text-lab-text transition-colors"
                    >
                      &ldquo;{q}&rdquo;
                    </button>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            turns.map((turn) => (
              <div key={turn.id} className="space-y-3 border-b border-lab-border pb-6 last:border-b-0">
                {/* User Prompt */}
                <div className="bg-lab-elevated border border-lab-border rounded-md px-4 py-3 ml-auto max-w-[85%]">
                  <div className="text-[10px] font-mono uppercase text-lab-muted mb-1">
                    Research Query · {editionCode} · {turn.retrievalMode}
                  </div>
                  <p className="text-sm text-lab-text">{turn.question}</p>
                </div>

                {/* Generated Explanation Panel */}
                <div className="border border-lab-border bg-lab-bg rounded-md p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-lab-muted">
                    <span className="text-lab-gold uppercase">
                      {turn.mode === "search-only"
                        ? "Retrieval Summary"
                        : "Generated Explanation (Grounded)"}
                    </span>
                    {turn.model && (
                      <span>
                        {turn.provider} · {turn.model}
                      </span>
                    )}
                  </div>

                  {turn.analyticsContext && (
                    <div className="text-xs font-mono bg-lab-surface border border-lab-border rounded px-3 py-2 text-lab-text">
                      Deterministic check: {turn.analyticsContext}
                    </div>
                  )}

                  {turn.status === "error" && turn.errorDetail && (
                    <div className="flex items-start gap-2 text-xs border border-amber-500/40 bg-amber-500/10 rounded p-3 text-lab-text">
                      <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
                      <div>
                        <p className="font-medium">Generation unavailable</p>
                        <p className="text-lab-muted mt-0.5">{turn.errorDetail}</p>
                      </div>
                    </div>
                  )}

                  {turn.answer ? (
                    <div className="text-sm leading-relaxed text-lab-text whitespace-pre-wrap">
                      {turn.answer}
                    </div>
                  ) : turn.status === "streaming" ? (
                    <p className="text-xs text-lab-muted animate-pulse">
                      Retrieving passages and generating response...
                    </p>
                  ) : null}

                  {turn.citations.length > 0 && (
                    <div className="pt-2 border-t border-lab-border flex flex-wrap items-center gap-1.5">
                      <span className="text-[11px] text-lab-muted mr-1 inline-flex items-center gap-1">
                        <BookMarked className="h-3 w-3 text-lab-gold" />
                        Verified citations:
                      </span>
                      {turn.citations.map((cit) => {
                        const matched = turn.evidence.find(
                          (e) => e.citation === cit
                        );
                        return (
                          <button
                            key={cit}
                            type="button"
                            disabled={!matched}
                            onClick={() =>
                              matched &&
                              onOpenPassage({
                                editionCode: matched.edition_code,
                                bookCode: matched.book_code,
                                chapter: matched.chapter_number,
                                verseLabel: matched.verse_label,
                              })
                            }
                            className="font-mono text-[11px] px-2 py-0.5 rounded border border-lab-gold/40 bg-lab-gold-soft text-lab-gold hover:bg-lab-gold/20"
                          >
                            {cit}
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>

                {/* Retrieved Passage Evidence Panel (Separated from AI Prose) */}
                {turn.evidence.length > 0 && (
                  <div className="space-y-2">
                    <div className="text-[11px] uppercase tracking-wider font-medium text-lab-muted flex items-center gap-2">
                      <Search className="h-3.5 w-3.5 text-lab-gold" />
                      Retrieved Source Scripture ({turn.evidence.length} passages)
                    </div>
                    <div className="grid grid-cols-1 gap-2">
                      {turn.evidence.map(renderPassageCard)}
                    </div>
                  </div>
                )}
              </div>
            ))
          )}
        </div>

        {/* Input Form */}
        <form
          onSubmit={handleSubmit}
          className="p-4 border-t border-lab-border flex items-center gap-2.5"
        >
          <input
            type="text"
            value={questionInput}
            onChange={(e) => setQuestionInput(e.target.value)}
            placeholder={
              assistantMode === "rag"
                ? "Ask a textual research question..."
                : "Search passages by meaning or keywords..."
            }
            aria-label="Research question input"
            className="flex-1 bg-lab-bg border border-lab-border focus:border-lab-gold rounded px-3.5 py-2 text-sm text-lab-text placeholder:text-lab-muted/70 focus:outline-none"
          />
          {submitting ? (
            <button
              type="button"
              onClick={() => abortRef.current?.abort()}
              className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium rounded border border-red-500/50 bg-red-500/10 text-red-300 hover:bg-red-500/20 transition-colors"
            >
              <Square className="h-3.5 w-3.5" />
              Stop
            </button>
          ) : (
            <button
              type="submit"
              disabled={!questionInput.trim()}
              className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium rounded border border-lab-gold/60 bg-lab-gold-soft text-lab-text hover:bg-lab-gold/20 disabled:opacity-40 transition-colors"
            >
              <Send className="h-3.5 w-3.5" />
              {assistantMode === "rag" ? "Ask" : "Search"}
            </button>
          )}
        </form>
      </section>
    </div>
  );
}
