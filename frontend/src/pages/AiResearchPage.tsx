import { useState, type FormEvent } from "react";
import { BookMarked, Info, Send, Sparkles } from "lucide-react";
import type { NavSectionId } from "../components/layout/navItems";

interface AiResearchPageProps {
  editionCode: string;
  onNavigate: (section: NavSectionId) => void;
}

interface ChatMessage {
  id: string;
  role: "user" | "system-notice";
  content: string;
  timestamp: string;
}

const EXAMPLE_QUESTIONS = [
  "Which chapters in Isaiah and Romans use shepherd or light imagery?",
  "Compare the frequency of 'covenant' across Genesis, Exodus, and Hebrews.",
  "Summarize the passages in the Psalms that include Selah markers.",
];

export function AiResearchPage({ editionCode, onNavigate }: AiResearchPageProps) {
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed) return;

    const now = new Date().toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    });

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      content: trimmed,
      timestamp: now,
    };

    const noticeMsg: ChatMessage = {
      id: `s-${Date.now() + 1}`,
      role: "system-notice",
      content:
        "AI Research Assistant is awaiting M5 backend RAG & Ollama integration. No LLM endpoint is active yet, so BibliaX will not generate unverified or simulated answers. You can run exact word, phrase, and book comparisons deterministically in Bible Explorer or Analytics today.",
      timestamp: now,
    };

    setMessages((prev) => [...prev, userMsg, noticeMsg]);
    setInput("");
  };

  return (
    <div className="space-y-5 max-w-4xl mx-auto">
      {/* Honest M5 Readiness Notice */}
      <div className="border border-lab-gold/40 bg-lab-gold-soft rounded-md p-4 flex items-start gap-3">
        <Info className="h-4 w-4 text-lab-gold shrink-0 mt-0.5" />
        <div className="text-xs sm:text-sm space-y-1">
          <p className="font-medium text-lab-text">
            AI Research Assistant — Staged for Milestone M5 (RAG + Ollama)
          </p>
          <p className="text-lab-muted">
            Per BibliaX AI rules, the assistant will route statistical questions to SQL/Python
            and semantic queries to <span className="font-mono">pgvector</span> RAG with
            strict citation verification. Backend AI endpoints are not active in M4.
          </p>
        </div>
      </div>

      {/* Chat Workspace */}
      <section className="border border-lab-border bg-lab-surface rounded-md flex flex-col min-h-[460px]">
        {/* Header */}
        <div className="px-5 py-3.5 border-b border-lab-border flex items-center justify-between text-xs">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-lab-gold" />
            <span className="font-semibold text-lab-text">
              Research Query Workspace
            </span>
          </div>
          <span className="font-mono text-lab-muted">
            Corpus: {editionCode} · Status: Awaiting M5
          </span>
        </div>

        {/* Message Thread / Welcome State */}
        <div className="flex-1 p-5 space-y-4 overflow-y-auto">
          {messages.length === 0 ? (
            <div className="space-y-6 py-4">
              <div className="space-y-2 max-w-xl">
                <h2 className="text-lg font-serif font-semibold text-lab-text">
                  Evidence-Grounded Biblical Research
                </h2>
                <p className="text-xs sm:text-sm text-lab-muted leading-relaxed">
                  Once M5 is connected, questions entered here will return descriptive,
                  non-doctrinal answers backed by exact biblical references and verified
                  Python analytics.
                </p>
              </div>

              <div className="space-y-2">
                <div className="text-[11px] uppercase tracking-wider font-medium text-lab-muted">
                  Example Research Prompts
                </div>
                <div className="grid grid-cols-1 gap-2">
                  {EXAMPLE_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => setInput(q)}
                      className="text-left text-xs sm:text-sm px-3.5 py-2.5 rounded border border-lab-border bg-lab-bg hover:border-lab-gold/60 text-lab-text transition-colors"
                    >
                      &ldquo;{q}&rdquo;
                    </button>
                  ))}
                </div>
              </div>

              {/* Citation Design Preview */}
              <div className="border border-lab-border bg-lab-bg rounded p-4 space-y-2">
                <div className="flex items-center gap-2 text-[11px] uppercase tracking-wider text-lab-gold font-mono">
                  <BookMarked className="h-3.5 w-3.5" />
                  Citation Format Specification
                </div>
                <p className="text-xs text-lab-muted">
                  Every future assistant claim will cite retrieved passages in the form{" "}
                  <span className="font-mono text-lab-text">[WEB | Genesis 1:1]</span> or
                  deterministic tool output scope without fabricating statistics.
                </p>
              </div>
            </div>
          ) : (
            messages.map((m) => (
              <div
                key={m.id}
                className={`rounded-md p-3.5 text-sm border ${
                  m.role === "user"
                    ? "bg-lab-elevated border-lab-border ml-auto max-w-[85%]"
                    : "bg-lab-bg border-lab-gold/30 max-w-[90%]"
                }`}
              >
                <div className="flex items-center justify-between text-[10px] font-mono uppercase text-lab-muted mb-1">
                  <span>{m.role === "user" ? "Researcher" : "System Status"}</span>
                  <span>{m.timestamp}</span>
                </div>
                <p className="text-lab-text leading-relaxed">{m.content}</p>
                {m.role === "system-notice" && (
                  <div className="mt-2.5 flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => onNavigate("explorer")}
                      className="text-xs text-lab-gold hover:underline"
                    >
                      Search in Bible Explorer →
                    </button>
                    <button
                      type="button"
                      onClick={() => onNavigate("analytics")}
                      className="text-xs text-lab-gold hover:underline"
                    >
                      Run Analytics Query →
                    </button>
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
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a research question (e.g. compare terminology or locate passages)..."
            aria-label="Research question input"
            className="flex-1 bg-lab-bg border border-lab-border focus:border-lab-gold rounded px-3.5 py-2 text-sm text-lab-text placeholder:text-lab-muted/70 focus:outline-none"
          />
          <button
            type="submit"
            disabled={!input.trim()}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium rounded border border-lab-gold/60 bg-lab-gold-soft text-lab-text hover:bg-lab-gold/20 disabled:opacity-40 transition-colors"
          >
            <Send className="h-3.5 w-3.5" />
            Submit
          </button>
        </form>
      </section>
    </div>
  );
}
