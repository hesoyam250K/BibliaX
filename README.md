# BibliaX

**Open-source computational Bible research, linguistic analytics, and grounded AI retrieval platform.**

BibliaX combines a normalized USFM Bible corpus in **PostgreSQL 16 + pgvector**, a deterministic **Python analytics engine**, a **React + TypeScript** research workspace, and a **citation-verified local RAG assistant** powered by `BAAI/bge-small-en-v1.5` embeddings and **Ollama**.

---

## Key Capabilities

- **Normalized Bible Ingestion (USFM -> PostgreSQL):** Pure-Python USFM 3.0 parser with edition-scoped versification, provenance metadata, checksum verification, and SHA-256 content hashes. Pre-configured for the **World English Bible (WEB)** (`81` books, `1,402` chapters, `38,058` verses, `38,029` embeddable verses).
- **Deterministic Text & Linguistic Analytics:** Reproducible Python/Pandas/NumPy analytics independent of any AI model—corpus overview, stopword-aware word frequencies, vocabulary richness (type-token ratio, hapax legomena), book comparisons, chapter distributions, and n-gram phrase analysis.
- **Hybrid Semantic & Lexical Search (`pgvector`):** Combines explicit scripture reference resolution (`Genesis 1:1-3`, `John 1`, `Psalm 23:1`), PostgreSQL full-text search (`tsvector` + OR `to_tsquery`), and 384-dimensional `BAAI/bge-small-en-v1.5` cosine similarity with an HNSW index.
- **Grounded AI Research Assistant (Ollama):** Optional local LLM synthesis (`llama3.2` by default) constrained strictly to retrieved passages and deterministic analytics, with SSE streaming, Stop/Cancel support, inline `[Book Chapter:Verse]` citation verification, and non-corpus / greeting guardrails.
- **Interactive Research UI:** Six lazy-loaded workspace views (`Overview`, `Bible Explorer`, `Analytics`, `Connections`, `AI Research`, `Library`) styled with a high-contrast academic light theme.

---

## Architecture & Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Database** | PostgreSQL 16 + `pgvector` | Normalized editions, books, chapters, verses, `tsv` GIN FTS, and `verse_embeddings` (384-dim HNSW) |
| **Migrations** | Alembic + SQLAlchemy 2.x | Schema management (`0001_initial_schema`, `0002_verse_embeddings`) |
| **Backend API** | Python 3.12+ / FastAPI / Pydantic v2 | Core corpus, analytics, embedding, search, and RAG/SSE endpoints under `/api/v1` |
| **Analytics** | Pandas / NumPy / pure Python | Deterministic corpus statistics, comparisons, and n-gram extraction |
| **Embeddings** | `sentence-transformers` (`BAAI/bge-small-en-v1.5`) | Local CPU/GPU verse encoding and query vectorization |
| **LLM Provider** | Ollama (`llama3.2` default) | Local Open-weights synthesis via `http://localhost:11434` (`/api/chat`) |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide | Explorer, analytics dashboards, co-occurrence connections, and streaming AI research chat |

For deeper design documentation, see:
- [`ARCHITECTURE.md`](ARCHITECTURE.md)
- [`DATA_STANDARDS.md`](DATA_STANDARDS.md)
- [`AI_RULES.md`](AI_RULES.md)
- [`ROADMAP.md`](ROADMAP.md)
- [`CONTRIBUTING.md`](CONTRIBUTING.md)

---

## Prerequisites

- **Docker Desktop** (or local PostgreSQL 16 with the `pgvector` extension)
- **Python 3.12+**
- **Node.js 20+** and `npm`
- **Ollama** (optional for retrieval-only mode; required for grounded AI generation)

---

## Quick Start (Recommended Local Development)

### 1. Configure Environment Variables

Copy `.env.example` to `.env` at the repository root and adjust values if needed:

```bash
cp .env.example .env
```

Never commit `.env` or secret credentials to version control.

### 2. Start PostgreSQL with `pgvector`

```bash
docker compose up -d
```

This starts the `bibliax-postgres` container (`pgvector/pgvector:pg16`) on port `5432` with persistent volume `pgdata` and enables the `vector` extension automatically.

### 3. Set Up the Python Backend & Run Migrations

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment and install dependencies:

- **Windows (PowerShell):**
  ```powershell
  .\.venv\Scripts\Activate.ps1
  pip install -e ".[dev]"
  alembic upgrade head
  ```
- **macOS / Linux:**
  ```bash
  source .venv/bin/activate
  pip install -e ".[dev]"
  alembic upgrade head
  ```

### 4. Download & Ingest the World English Bible (WEB)

Download the official **World English Bible Classic USFM** archive (`eng-web_usfm.zip`) from eBible.org (`https://eBible.org/Scriptures/eng-web_usfm.zip`), place it in `data/raw/WEB/eng-web_usfm.zip`, and extract its `*.usfm` files into `data/raw/WEB/extracted/`:

```bash
# Inside backend/ with venv activated
python -m app.ingestion.cli --edition WEB
```

Expected ingested counts for WEB:
- **81 books** (`39` OT, `27` NT, `15` Deuterocanon/Apocrypha)
- **1,402 chapters**
- **38,058 verses** (`38,029` non-empty verses eligible for semantic embedding)

> **Source & License Attribution:** The **World English Bible (WEB)** is sourced from [eBible.org](https://eBible.org/) (`eng-web`) and is in the **Public Domain**. *"World English Bible"* is a trademark of eBible.org. Source files live under `data/raw/` (gitignored) with provenance recorded in the `editions` table.

### 5. Generate Verse Embeddings (`pgvector`)

Generate 384-dimensional `BAAI/bge-small-en-v1.5` embeddings into `verse_embeddings` (first run downloads the model weights from Hugging Face):

```bash
# Inside backend/ with venv activated
python -m app.search.cli --edition WEB --batch-size 64
```

You can also inspect coverage via `GET /api/v1/embeddings/status?edition=WEB`.

### 6. Configure Ollama (Optional AI Synthesis)

Install Ollama, ensure the service is running on `http://localhost:11434`, and pull the configured model:

```bash
ollama pull llama3.2
```

If Ollama is stopped or unavailable, all Bible reading, full-text search, semantic/hybrid retrieval, and deterministic analytics endpoints continue working normally, and the AI Research page still supports **Retrieval Only** mode.

### 7. Start Backend & Frontend Dev Servers

```bash
# Terminal 1 — Backend (from backend/)
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — Frontend (from frontend/)
npm install
npm run dev -- --host localhost --port 5173
```

Open **`http://localhost:5173`** in your browser (API docs available at **`http://127.0.0.1:8000/docs`**).

---

## Optional Full-Stack Docker Compose

By default, `docker compose up -d` starts **only `postgres`** so local Python/Vite development works directly without rebuilding images.

To build and run the containerized frontend and backend alongside PostgreSQL:

```bash
docker compose --profile fullstack up -d --build
```

- Frontend container: `http://localhost:3000`
- Backend container: `http://localhost:8000`
- Containerized backend connects to host Ollama via `http://host.docker.internal:11434` (`DOCKER_OLLAMA_BASE_URL` / `extra_hosts`). Run database migrations and USFM/embedding CLI jobs from `backend/` or `docker compose exec backend ...`.

---

## API Surface (`/api/v1`)

- **Core Corpus:** `GET /health`, `GET /editions`, `GET /books`, `GET /books/{book_id}`, `GET /verses`
- **Deterministic Analytics:** `GET /analytics/overview`, `/analytics/words`, `/analytics/vocabulary`, `/analytics/books`, `/analytics/books/compare`, `/analytics/chapters`, `/analytics/phrases`
- **Search & Embeddings:** `GET /search/semantic`, `GET /embeddings/status`, `POST /embeddings/generate`
- **AI Research Assistant:** `GET /ai/health`, `POST /ai/ask`, `POST /ai/ask/stream` (SSE)

---

## Running Tests & Production Build

```bash
# Backend unit & API tests (from backend/)
pytest -v

# Frontend TypeScript check & Vite production bundle (from frontend/)
npm run build
```

---

## Known Limitations

- **CPU LLM Latency:** Running `llama3.2` on CPU typically runs at ~2–4 tokens/sec. Cold model load + generation can take tens of seconds (read timeout defaults to `180s` with `OLLAMA_NUM_PREDICT=320`).
- **Single Default Edition:** Only **World English Bible (`WEB`)** is currently configured for ingestion (`--edition WEB`), though the database schema is edition-scoped to support additional open-license translations.
- **Corpus Scope:** Semantic embeddings cover the `38,029` verses with non-empty cleaned text (`29` structural/empty verse markers are omitted from vector indexing).
- **Non-Doctrinal Research Guardrails:** BibliaX surfaces verse evidence and statistical patterns; it refuses out-of-corpus general questions when retrieval evidence falls below threshold and reports explicit reference/lexical matches without inventing citations.

---

## License

Code in this repository is licensed under the **MIT License** (see [`LICENSE`](LICENSE)). Underlying Bible texts remain subject to their respective source licenses and public-domain notices (`eBible.org` / World English Bible).
