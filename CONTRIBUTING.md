# Contributing to BibliaX

Thank you for contributing to BibliaX! Please review [ARCHITECTURE.md](./ARCHITECTURE.md), [DATA_STANDARDS.md](./DATA_STANDARDS.md), and [AI_RULES.md](./AI_RULES.md) before opening a pull request.

## Engineering Principles

1. **Simplicity & Modularity:** Keep the seven architectural layers cleanly separated. Avoid unnecessary abstractions, premature micro-services, or heavy frameworks.
2. **Free & Open-Source First:** Do not introduce paid APIs, proprietary SDKs, or mandatory cloud dependencies.
3. **Deterministic Core:** Keep analytics, ingestion, and search 100% functional without an LLM running.
4. **Academic Tone:** UI copy, documentation, and AI prompts must remain neutral, scholarly, and non-doctrinal.

## Code Standards

- **Python (`backend/`):**
  - Target Python 3.12+.
  - Use explicit type hints, Pydantic v2 schemas for API boundaries, and concise docstrings.
  - Keep database queries parameterized; never interpolate user or AI strings into raw SQL.
  - Write unit tests under `backend/tests/` for parsers, analytics math, and API endpoints.
- **TypeScript / React (`frontend/`):**
  - Strict TypeScript (`strict: true`), functional components, and Tailwind CSS utility styling matching the research laboratory aesthetic.
  - Keep API types aligned with backend OpenAPI schemas.

## Dataset & Translation Contributions

- All new translations or reference datasets must include full source URLs, checksums, and compatible open licenses (Public Domain, CC0, CC-BY, or verified redistributable license).
- Do not commit large raw Bible archives or generated embedding dumps directly to Git; add reproducible download/ingestion instructions instead.

## Workflow

1. Create a focused branch from `main` (e.g., `feat/usfm-ingestion`, `fix/verse-label-sort`).
2. Keep changes scoped to a single milestone or issue.
3. Ensure tests and linters pass locally before requesting review.
4. Describe verification steps and any schema/environment changes in your pull request.
