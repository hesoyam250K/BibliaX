# BibliaX

**BibliaX** is an open-source biblical research and computational text analysis platform. It makes biblical texts searchable, explorable, and measurable using software engineering, statistics, graph analysis, and evidence-grounded AI.

> **Scope:** BibliaX focuses strictly on textual, linguistic, structural, and computational analysis—not theological interpretation, preaching, or generating religious doctrine.

## Core Capabilities (Planned)

- **Explore & Compare:** Browse passages across translations with edition-aware versification and provenance tracking.
- **Search & Retrieve:** Combine exact keyword/phrase search (PostgreSQL full-text) with semantic vector search (`pgvector` + Sentence Transformers).
- **Computational Analytics:** Measure word frequencies, vocabulary richness, distributions, and co-occurrence networks via Python (`pandas`, `numpy`, `networkx`).
- **Entity & Graph Exploration:** Inspect textual relationships among people, places, events, and cross-references.
- **Grounded AI Research Assistant:** Query the corpus via RAG with strict citation and tool-routing boundaries (local Ollama or pluggable model providers).
- **Open Research Library:** Track dataset attributions, licenses, and future community annotations.

## Technology Stack

- **Backend:** Python 3.12+, FastAPI
- **Database:** PostgreSQL with `pgvector` (self-hosted via Docker; no mandatory cloud lock-in)
- **Analytics:** Pandas, NumPy, NetworkX
- **AI & Embeddings:** Sentence Transformers, Ollama (local default), provider-agnostic RAG interface
- **Frontend:** React, TypeScript, Tailwind CSS
- **Infrastructure:** Docker, Docker Compose, GitHub

## Repository Structure

```text
BibliaX/
├── backend/
│   ├── app/
│   │   ├── ingestion/   # USFM parsing and translation loaders
│   │   ├── db/          # PostgreSQL + pgvector schemas and queries
│   │   ├── analytics/   # Pandas, NumPy, NetworkX computation engine
│   │   ├── search/      # Full-text, hybrid, and semantic retrieval
│   │   ├── ai/          # Model-provider abstraction, RAG, guardrails
│   │   ├── api/         # FastAPI endpoints and schemas
│   │   └── core/        # Settings, logging, DB lifecycle
│   └── tests/           # Unit, ingestion, and API verification tests
├── frontend/
│   └── src/             # React + TypeScript + Tailwind UI
├── data/
│   ├── raw/             # Local USFM source archives (gitignored)
│   └── processed/       # Normalized intermediate exports (gitignored)
├── infra/               # Dockerfiles and container orchestration
├── ARCHITECTURE.md      # System design, layers, and technical decisions
├── ROADMAP.md           # M0–M6 milestones and 7-day prototype plan
├── DATA_STANDARDS.md    # USFM ingestion, versification, and licensing rules
├── AI_RULES.md          # Grounding, RAG boundaries, and SQL safety rules
└── CONTRIBUTING.md      # Contribution workflow and engineering standards
```

## Current Status

**Milestone M0 (Initialisation):** Project structure, architectural blueprint, data standards, AI guardrails, and milestone roadmap established. No application code or datasets have been installed yet.

## License & Data Provenance

All code dependencies prioritize free and open-source licenses. Each biblical edition stored in BibliaX retains its explicit source URL, license identifier, and copyright/public-domain status in the database. See [DATA_STANDARDS.md](./DATA_STANDARDS.md) for details.
