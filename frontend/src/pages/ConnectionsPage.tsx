import { useState } from "react";
import { GitFork, Info, Network } from "lucide-react";

interface ConnectionsPageProps {
  editionCode: string;
}

type NodeScope = "all" | "people" | "places" | "events" | "books" | "cross-references";

const SCOPE_DESCRIPTIONS: Record<NodeScope, string> = {
  all: "Unified graph workspace combining extracted USFM cross-references, co-occurring terms, and annotated entities.",
  people: "Named biblical figures and co-occurrence edges computed across chapters and books.",
  places: "Geographic references and narrative movement links across biblical corpora.",
  events: "Event nodes grounded to explicit verse ranges and cross-referenced accounts.",
  books: "Inter-book lexical similarity and quotation/allusion networks.",
  "cross-references": "Explicit textual cross-references extracted from USFM \\x markers and open cross-reference tables.",
};

export function ConnectionsPage({ editionCode }: ConnectionsPageProps) {
  const [scope, setScope] = useState<NodeScope>("all");

  return (
    <div className="space-y-6">
      {/* Honest Backend Readiness Banner */}
      <div className="border border-lab-gold/40 bg-lab-gold-soft rounded-md p-4 flex items-start gap-3">
        <Info className="h-4 w-4 text-lab-gold shrink-0 mt-0.5" />
        <div className="text-xs sm:text-sm space-y-1">
          <p className="font-medium text-lab-text">
            Connections Graph Engine — Awaiting Backend Graph Endpoints
          </p>
          <p className="text-lab-muted">
            NetworkX-powered entity, co-occurrence, and cross-reference graph endpoints are
            not yet exposed by the FastAPI backend. No relationship edges are fabricated in
            this preview; this workspace is prepared for direct integration once the graph
            service is implemented.
          </p>
        </div>
      </div>

      {/* Scope Controls */}
      <div className="border border-lab-border bg-lab-surface rounded-md p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap gap-1.5">
          {(
            [
              ["all", "All Nodes"],
              ["people", "People"],
              ["places", "Places"],
              ["events", "Events"],
              ["books", "Books"],
              ["cross-references", "Cross-References"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => setScope(id)}
              className={`px-3 py-1.5 text-xs rounded border transition-colors ${
                scope === id
                  ? "border-lab-gold bg-lab-gold-soft text-lab-text font-medium"
                  : "border-lab-border bg-lab-bg text-lab-muted hover:text-lab-text"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
        <span className="font-mono text-xs text-lab-muted">
          Target edition: {editionCode}
        </span>
      </div>

      {/* Graph Canvas Placeholder */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <section className="lg:col-span-2 border border-dashed border-lab-border bg-lab-surface/60 rounded-md p-10 flex flex-col items-center justify-center text-center min-h-[340px] space-y-3">
          <div className="h-11 w-11 rounded-full border border-lab-border bg-lab-bg flex items-center justify-center">
            <Network className="h-5 w-5 text-lab-gold" />
          </div>
          <h3 className="text-sm font-semibold text-lab-text">
            Interactive Graph Viewport ({scope.replace("-", " ")})
          </h3>
          <p className="text-xs text-lab-muted max-w-md leading-relaxed">
            {SCOPE_DESCRIPTIONS[scope]}
          </p>
          <span className="font-mono text-[11px] px-2.5 py-1 rounded border border-lab-border bg-lab-bg text-lab-muted">
            Planned endpoint: GET /api/v1/analytics/connections
          </span>
        </section>

        {/* Architecture Readiness Panel */}
        <aside className="border border-lab-border bg-lab-surface rounded-md p-5 space-y-4">
          <div className="flex items-center gap-2">
            <GitFork className="h-4 w-4 text-lab-gold" />
            <h3 className="text-sm font-semibold text-lab-text">
              Planned Graph Capabilities
            </h3>
          </div>
          <ul className="space-y-3 text-xs text-lab-muted">
            <li className="border-l-2 border-lab-gold/50 pl-3">
              <strong className="text-lab-text block">USFM Cross-Reference Network</strong>
              Link source and target passages from preserved{" "}
              <span className="font-mono">\x</span> metadata records.
            </li>
            <li className="border-l-2 border-lab-border pl-3">
              <strong className="text-lab-text block">Lexical Co-Occurrence Graph</strong>
              Compute NetworkX centrality and term clusters across chapters and books.
            </li>
            <li className="border-l-2 border-lab-border pl-3">
              <strong className="text-lab-text block">Entity &amp; Place Provenance</strong>
              Attach verifiable biblical references to every person, place, and event edge.
            </li>
          </ul>
        </aside>
      </div>
    </div>
  );
}
