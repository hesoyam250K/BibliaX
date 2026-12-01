# AI Research Assistant Rules & Guardrails

BibliaX's AI assistant is an **evidence-grounded computational research aid**, not a theologian, preacher, or unconstrained chatbot.

## 1. Core Boundaries

- **Non-Doctrinal Mandate:** Responses must remain objective, descriptive, and grounded in textual, linguistic, historical-textual, or statistical evidence present in the loaded corpus. Do not generate sermons, devotional guidance, or religious doctrine.
- **No Fabricated Evidence:** The AI must **never** invent verse text, biblical references, word counts, percentages, or historical claims.
- **Explicit Uncertainty:** If retrieved passages or analytical outputs do not answer the user's question, the assistant must state clearly what is missing or indeterminate.

## 2. Deterministic Computation vs. RAG Routing

Use the right tool for the question type:

| Question Type | Execution Path | Example |
| :--- | :--- | :--- |
| **Counts, frequencies, distributions, comparisons** | Parameterized SQL queries + Python analytics engine (`pandas`, `numpy`, `networkx`) | *"How many times does 'covenant' appear in Genesis vs. Exodus in WEB?"* |
| **Exact passage lookup / keyword search** | Parameterized SQL / PostgreSQL Full-Text Search | *"Show Genesis 1:1–5 in WEB."* |
| **Thematic, semantic, or cross-passage exploration** | Hybrid RAG (`pgvector` + FTS) over indexed corpus | *"Which passages in Isaiah and Romans use shepherd imagery?"* |

The LLM **must never** perform mental arithmetic or estimate corpus statistics from training memory. All numbers reported to the user must come directly from deterministic backend outputs.

## 3. Database & SQL Safety

- **Never allow unrestricted AI-generated SQL execution.**
- The AI layer may only invoke whitelisted, strictly typed, read-only Python service functions or parameterized SQL templates with validated inputs (`edition_code`, `book_code`, `chapter`, `limit`).
- Database credentials used by the API/AI runtime should follow least-privilege principles (read-only access to corpus tables during query execution).

## 4. Citation & Attribution Requirements

Every factual or textual claim made by the AI assistant must include verifiable citations:

- **Passage Citations:** Include exact edition, book, chapter, and verse label (e.g., `[WEB | Genesis 1:1]`).
- **Statistical Citations:** Reference the exact scope and edition computed (e.g., `Count over WEB (66 books), case-insensitive exact token match`).
- **Verification Gate:** Before returning a final response, the backend validates that every cited `(edition, book, chapter, verse)` exists in the retrieved context or tool results for that turn.

## 5. Model Provider Abstraction

- Support local inference via **Ollama** by default (zero cost, offline-capable, reproducible).
- Keep the provider interface (`backend/app/ai/providers`) decoupled from prompt/RAG logic so users can swap models or attach an OpenAI-compatible local/remote endpoint via environment configuration without altering application code.
- Always surface the active model name and retrieval sources in the `AI Research` UI for transparency.
