# Roadmap & Implementation Plan

BibliaX follows a progressive milestone schedule (**M0–M6**) aimed at delivering a working, verifiable prototype within **7 days**, prioritizing reliability and simplicity over premature abstraction.

## 7-Day Prototype Plan

| Day | Milestone | Scope & Deliverables | Status | Exit Criteria |
| :--- | :--- | :--- | :--- | :--- |
| **Day 1** | **M0: Foundation & Config** | Folder layout, documentation, `.gitignore`, `.env.example`, architecture & AI rules alignment. | **Completed** | Docs approved; workspace ready for M1. |
| **Day 2** | **M1: Bible Data Ingestion** | Python USFM ingestion pipeline for World English Bible (WEB) from `ebible.org`; provenance & license metadata capture; validation checks (`81` books, `1,402` chapters, `38,058` verses). | **Completed** | WEB USFM parses cleanly into reproducible JSON/DB records with zero dropped verses. |
| **Day 3** | **M2: Database & Backend API** | Docker Compose (`postgres` + `pgvector`), SQL schema + Alembic migrations (`0001_initial_schema`, `0002_verse_embeddings`), idempotent DB loader, core FastAPI endpoints (`/health`, `/editions`, `/books`, `/verses`). | **Completed** | API serves WEB passages and PostgreSQL FTS results locally with passing tests. |
| **Day 4** | **M3: Python Analytics Engine** | Deterministic Pandas/NumPy modules: corpus summary, word frequency, vocabulary richness, book/chapter distributions, book comparison, n-gram phrase analysis; `/analytics/*` API routes. | **Completed** | Reproducible analytics JSON verified by unit tests against known corpus counts. |
| **Day 5** | **M4: Frontend & Bible Explorer** | React + TypeScript + Vite + Tailwind scaffold; academic light theme; navigation shell (`Overview`, `Bible Explorer`, `Analytics`, `Connections`, `AI Research`, `Library`); live Explorer, Recharts Analytics, SVG Connections graph, and Library views. | **Completed** | End-to-end UI displays live WEB text, search, charts, and provenance metadata. |
| **Day 6** | **M5: RAG & AI Research Assistant** | `BAAI/bge-small-en-v1.5` verse embeddings (`38,029 / 38,029` embeddable verses indexed via `pgvector` HNSW), hybrid search (FTS + vector), Ollama provider interface, intent router + citation verification, `/ai/ask` & `/ai/ask/stream` SSE, `AI Research` UI. | **Completed** | Assistant answers research questions strictly citing retrieved WEB references or deterministic analytics. |
| **Day 7** | **M6: Final QA, Docs & Release Readiness** | Explicit reference resolution (`Genesis 1:1-3`, `John 1`), OR-based FTS + calibrated gating, Ollama read timeout (`180s`) & `num_predict`, lazy route chunks, stream cancel & verse scroll, full `README.md`, MIT `LICENSE`, and optional full-stack Dockerfiles/Compose profile. | **Completed** | Tests, TypeScript/Vite production build, live Ollama E2E checks, and `docker compose --profile fullstack config` pass cleanly. |

## Detailed Milestone Breakdown

### M0 — Project Foundation & Configuration
- Establish repository structure and architectural guardrails.
- Confirm unresolved decisions (USFM parser, embedding model, Connections dataset, default UI theme).

### M1 — Bible Data Ingestion
- Fetch or load local WEB USFM archive from `ebible.org`.
- Parse USFM markers (`\id`, `\c`, `\v`, paragraphs, poetry, footnotes/cross-refs) cleanly.
- Record translation metadata: title, abbreviation (`WEB`), language, source URL, license (`Public Domain`), versification scheme, ingestion timestamp.
- Validate completeness against expected canon structure (OT + NT, plus optional Apocrypha/Deuterocanon flag).

### M2 — Database & Backend API
- Define relational tables (`editions`, `books`, `verses`, `verse_cross_references`, `verse_embeddings`).
- Create GIN full-text index on `verses.text_clean`.
- Implement FastAPI read endpoints with pagination, strict query validation, and OpenAPI schema.

### M3 — Python Analytics Engine
- Word tokenization and normalization (case-folding, punctuation stripping, optional stopword filtering).
- Per-edition, per-testament, and per-book frequency distributions.
- Vocabulary metrics (unique lemmas/tokens, type-token ratio, hapax legomena counts).
- NetworkX co-occurrence / cross-reference graph generation exported as node/edge payloads.

### M4 — Frontend & Bible Explorer
- Responsive layout with persistent sidebar/top navigation for all 6 sections.
- **Overview:** Corpus stats and quick search.
- **Bible Explorer:** Book/chapter reader, keyword search, translation metadata badge, future side-by-side comparison slot.
- **Analytics:** Clean bar/line charts for word frequency and book distribution.
- **Connections:** Interactive node-link graph for cross-references / entity co-occurrence.
- **Library:** Edition catalog, licensing, attribution, and dataset status.

### M5 — RAG & AI Research Assistant
- Offline/batch embedding generation for verses or sliding verse windows.
- Hybrid retrieval combining PostgreSQL FTS + `pgvector` cosine similarity.
- Deterministic routing: counts/statistics go to SQL/Python functions; conceptual/textual synthesis goes to RAG.
- Strict citation post-check ensuring referenced verses exist in the retrieved context.

### M6 — Integration, Testing & Deployment
- Containerize backend and frontend; wire `docker-compose.yml` with persistent Postgres volume.
- Run automated tests (ingestion integrity, API contracts, analytics accuracy, AI citation guardrails).
- Document local startup and Ollama configuration in `README.md`.
