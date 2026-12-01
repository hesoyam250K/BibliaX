# Architecture

BibliaX is structured as a modular, self-hostable monolith with strict separation across seven functional layers. Core search and computational analytics operate independently of the AI assistant.

## 1. Architectural Layers

```text
+-------------------------------------------------------------------+
| 7. Frontend Interface (React, TypeScript, Tailwind CSS)           |
|    Views: Overview | Bible Explorer | Analytics | Connections     |
|           AI Research | Library                                   |
+-------------------------------------------------------------------+
                                  | REST / JSON
+-------------------------------------------------------------------+
| 6. Backend API (FastAPI)                                          |
|    Validation, routing, pagination, structured error responses    |
+-------------------------------------------------------------------+
        |                   |                   |
        v                   v                   v
+---------------+  +-----------------+  +---------------------------+
| 3. Analytics  |  | 4. Search &     |  | 5. AI Research Assistant  |
|    Engine     |  |    Retrieval    |  |    Provider Interface,    |
| Pandas/NumPy/ |  | FTS + pgvector  |  |    RAG, Query Router,     |
| NetworkX      |  | Hybrid Ranking  |  |    Citation Verifier      |
+---------------+  +-----------------+  +---------------------------+
        \                   |                   /
         v                  v                  v
+-------------------------------------------------------------------+
| 2. Database & Data Management (PostgreSQL + pgvector)             |
|    Editions, Books, Verses, Cross-Refs/Entities, Embeddings       |
+-------------------------------------------------------------------+
                                  ^
                                  | Idempotent batch load
+-------------------------------------------------------------------+
| 1. Bible Data & Ingestion (Python USFM Pipeline)                  |
|    eBible.org USFM -> Normalized Verse & Provenance Records       |
+-------------------------------------------------------------------+
```

### Layer Responsibilities

1. **Bible Data & Ingestion (`backend/app/ingestion`)**
   - Parses structured USFM files (starting with World English Bible from `ebible.org`).
   - Preserves edition metadata, licensing, canon order, book codes (USFM standard IDs like `GEN`, `MAT`), chapter/verse labels, and clean text alongside optional structural markers.
2. **Database & Data Management (`backend/app/db`)**
   - PostgreSQL 16+ with `pgvector` extension.
   - Stores normalized editions, books, verses, token/word statistics caches (as needed), entity/connection records, and vector embeddings.
   - Local PostgreSQL via Docker Compose is chosen over Supabase to keep deployments zero-cost, offline-capable, and portable.
3. **Python Analytics Engine (`backend/app/analytics`)**
   - Pure Python computational modules using Pandas, NumPy, and NetworkX.
   - Computes word frequencies, type-token ratios, concordance distributions, term co-occurrence graphs, and translation comparisons directly from database records.
   - Completely decoupled from LLMs so every metric is deterministic and reproducible.
4. **Search & Retrieval (`backend/app/search`)**
   - **Lexical search:** PostgreSQL `tsvector` / GIN full-text search + exact/phrase matching.
   - **Semantic search:** Dense embeddings generated locally via `sentence-transformers` and indexed in `pgvector` (HNSW/IVFFlat).
   - **Hybrid retrieval:** Reciprocal Rank Fusion (RRF) combining lexical and semantic candidates, filtered by edition, testament, or book.
5. **AI Research Assistant (`backend/app/ai`)**
   - **Query Routing:** Routes structured/statistical queries to parameterized SQL or Python analytics functions; routes open-ended thematic/textual queries to RAG retrieval.
   - **Provider Interface:** Abstract LLM client supporting local **Ollama** by default and optional external OpenAI-compatible endpoints via configuration.
   - **Verification:** Enforces strict grounding—every reference and statistic in an AI response must trace back to retrieved passages or deterministic tool outputs (see [AI_RULES.md](./AI_RULES.md)).
6. **Backend API (`backend/app/api`)**
   - Thin FastAPI layer with Pydantic v2 request/response contracts, OpenAPI docs, health checks, and read-only analytical endpoints.
7. **Frontend Interface (`frontend/src`)**
   - Clean, academic research UI in React + TypeScript + Tailwind CSS.
   - Visual system: dark charcoal (`#121316` / `#1A1C20`) or warm off-white (`#F7F5F0`) surfaces, muted gold accents (`#B59449`), crisp serif/sans/mono typography pairing, generous whitespace, and zero ornamental clutter.
   - Six primary views: **Overview**, **Bible Explorer**, **Analytics**, **Connections**, **AI Research**, **Library**.

## 2. Key Architecture Decisions

| Decision | Choice | Rationale |
| :--- | :--- | :--- |
| Primary DB | Local PostgreSQL + `pgvector` | Self-hostable, free, ACID-compliant, combines relational, FTS, and vector search in one engine without cloud vendor lock-in. |
| Source Format | USFM from `ebible.org` | Standard machine-readable biblical markup; avoids fragile HTML scraping and preserves versification/footnotes cleanly. |
| Analytics Runtime | In-process Python (Pandas/NumPy/NetworkX) | Deterministic calculations kept separate from generative AI; directly testable. |
| Default AI & Embeddings | Ollama + Sentence Transformers | Runs 100% locally at zero API cost with privacy and offline portability. |
| Verse Identity | Edition-scoped `(edition_id, book_id, chapter, verse_num)` + canonical mapping table | Avoids assuming identical verse numbering across translations (e.g., Psalm headers, Deuterocanon, verse splits). |

## 3. Technical Risks & Open Decisions Requiring Approval

1. **USFM Parser Choice:** Use a battle-tested Python USFM parser (e.g., `usfm-grammar` or a minimal custom state-machine parser tailored to eBible USFM markers) — *needs selection before M1*.
2. **Embedding Model & Dimension:** Defaulting to `BAAI/bge-small-en-v1.5` (384-dim, fast CPU inference) vs. `all-MiniLM-L6-v2` (384-dim) vs. `nomic-embed-text` via Ollama. Affects vector column dimension (`vector(384)` vs `vector(768)`) and index build time.
3. **Versification Mapping Strategy:** For M1–M4, support single-edition browsing (WEB) cleanly while storing `canonical_ref` / `verse_label` (e.g., `17b`) so multi-translation parallel alignment (BSB, ASV) in later milestones can use an explicit cross-edition mapping table without schema rewrites.
4. **Connections Graph Data Source (M3/M4):** Decide whether initial Connections use purely corpus-derived co-occurrence/cross-reference networks from WEB footnotes + named-entity co-occurrence, or an open dataset such as OpenBible.info cross-references/geocoding.
5. **Default Theme Mode:** Confirm whether the UI launches in dark charcoal mode by default with a warm off-white toggle, or vice versa.
