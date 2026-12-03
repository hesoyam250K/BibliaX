"""Retrieval-augmented generation orchestration for the BibliaX AI Research Assistant."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
import json
import re
from typing import Any

from sqlalchemy.orm import Session

from app.ai.citations import verify_citations
from app.ai.prompts import build_rag_messages
from app.ai.providers.base import LLMProvider, ProviderError
from app.ai.providers.ollama import OllamaProvider
from app.analytics.service import search_phrase_analytics
from app.analytics.text_processing import tokenize_words
from app.core.config import get_settings
from app.search.embeddings import EmbeddingProvider
from app.search.retrieval import RetrievedPassage, SearchMode, retrieve_passages

_QUOTED_PHRASE_RE = re.compile(r"['\"]([^'\"]{2,80})['\"]")
_QUANT_HINT_RE = re.compile(
    r"\b(how many|count|frequency|occurrences|appear|appears)\b", re.IGNORECASE
)

_GREETING_EXACT = frozenset(
    {
        "hi",
        "hello",
        "hey",
        "greetings",
        "good morning",
        "good afternoon",
        "good evening",
        "how are you",
        "how are you doing",
        "whats up",
        "what's up",
        "thanks",
        "thank you",
        "bye",
        "goodbye",
        "help",
        "who are you",
        "what are you",
        "what can you do",
    }
)
_GREETING_TOKENS = frozenset(
    {
        "hi",
        "hello",
        "hey",
        "morning",
        "afternoon",
        "evening",
        "thanks",
        "thank",
        "you",
        "bye",
        "goodbye",
        "how",
        "are",
        "today",
        "there",
        "please",
        "ok",
        "okay",
    }
)


@dataclass(frozen=True)
class RagResponse:
    question: str
    edition_code: str
    answer: str
    evidence: list[RetrievedPassage]
    citations: list[RetrievedPassage]
    unverified_citations: list[str]
    analytics_context: str | None
    insufficient_evidence: bool
    provider: str
    model: str


def is_greeting_or_chitchat(question: str) -> bool:
    """Detect casual greetings or conversational small talk unrelated to biblical text research."""
    cleaned = re.sub(r"[^\w\s']", " ", question.lower()).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        return True
    if cleaned in _GREETING_EXACT:
        return True
    tokens = cleaned.split()
    if len(tokens) <= 5 and all(t in _GREETING_TOKENS for t in tokens):
        return True
    return False


def _greeting_reply(edition_code: str) -> str:
    return (
        f"Hello. I am the BibliaX Biblical Text Research Assistant (active edition: {edition_code}). "
        "Ask a passage, word/phrase, thematic, or comparative research question—for example:\n"
        "- \"What does Genesis 1:1-3 say?\"\n"
        "- \"How many times does 'in the beginning' appear in WEB?\"\n"
        "- \"Which passages discuss wisdom and knowledge?\"\n"
        "- \"Compare how Genesis 1 and John 1 describe light.\""
    )


def _has_sufficient_evidence(
    question: str,
    passages: list[RetrievedPassage],
    analytics_note: str | None,
) -> bool:
    """Guard against weak vector-only matches on out-of-corpus topics."""
    if analytics_note:
        return True
    if not passages:
        return False

    has_reference_or_lexical = any(
        p.match_type in ("reference", "lexical", "hybrid") for p in passages
    )
    if has_reference_or_lexical:
        return True

    # Pure semantic fallback: require stronger cosine similarity and non-trivial content overlap
    max_sem = max((p.semantic_score or 0.0) for p in passages)
    if max_sem < 0.67:
        return False

    q_terms = set(tokenize_words(question, exclude_stopwords=True))
    if not q_terms:
        return False
    corpus_tokens: set[str] = set()
    for p in passages:
        corpus_tokens.update(tokenize_words(p.text_clean, exclude_stopwords=True))
    return len(q_terms & corpus_tokens) > 0 or max_sem >= 0.72


def _maybe_build_analytics_context(
    db: Session,
    *,
    question: str,
    edition_code: str,
    book_code: str | None,
) -> str | None:
    """Attach deterministic phrase counts when the user asks a quantitative phrase question."""
    if not _QUANT_HINT_RE.search(question):
        return None
    quoted = _QUOTED_PHRASE_RE.findall(question)
    if not quoted:
        return None

    notes: list[str] = []
    for phrase in quoted[:2]:
        try:
            _ed, _bk, res = search_phrase_analytics(
                db,
                phrase=phrase,
                edition_code=edition_code,
                book_code=book_code,
                limit=5,
            )
            scope_lbl = f"{edition_code} ({book_code})" if book_code else edition_code
            notes.append(
                f"Exact phrase count for '{phrase}' in {scope_lbl}: "
                f"{res.total_occurrences} occurrences across {res.matching_verses_count} verses."
            )
        except Exception:
            continue
    return "\n".join(notes) if notes else None


class ResearchAssistantService:
    """Coordinates retrieval, deterministic context, grounded LLM generation, and citation checks."""

    def __init__(
        self,
        *,
        provider: LLMProvider | None = None,
        embedder: EmbeddingProvider | None = None,
    ) -> None:
        self.provider: LLMProvider = provider or OllamaProvider()
        self.embedder = embedder

    def retrieve_evidence(
        self,
        db: Session,
        *,
        question: str,
        edition_code: str | None = None,
        book_code: str | None = None,
        chapter: int | None = None,
        mode: SearchMode = "hybrid",
        top_k: int | None = None,
    ) -> tuple[str, list[RetrievedPassage], str | None]:
        settings = get_settings()
        ed_code = (edition_code or settings.default_edition).strip().upper()
        limit = top_k or settings.rag_default_top_k

        passages = retrieve_passages(
            db,
            query=question,
            edition_code=ed_code,
            book_code=book_code,
            chapter=chapter,
            mode=mode,
            limit=limit,
            embedder=self.embedder,
        )
        analytics_note = _maybe_build_analytics_context(
            db, question=question, edition_code=ed_code, book_code=book_code
        )
        return ed_code, passages, analytics_note

    async def ask(
        self,
        db: Session,
        *,
        question: str,
        edition_code: str | None = None,
        book_code: str | None = None,
        chapter: int | None = None,
        mode: SearchMode = "hybrid",
        top_k: int | None = None,
    ) -> RagResponse:
        settings = get_settings()
        ed_code = (edition_code or settings.default_edition).strip().upper()

        if is_greeting_or_chitchat(question):
            return RagResponse(
                question=question,
                edition_code=ed_code,
                answer=_greeting_reply(ed_code),
                evidence=[],
                citations=[],
                unverified_citations=[],
                analytics_context=None,
                insufficient_evidence=False,
                provider="bibliax-router",
                model="intent-guard",
            )

        ed_code, passages, analytics_note = self.retrieve_evidence(
            db,
            question=question,
            edition_code=ed_code,
            book_code=book_code,
            chapter=chapter,
            mode=mode,
            top_k=top_k,
        )

        if not _has_sufficient_evidence(question, passages, analytics_note):
            return RagResponse(
                question=question,
                edition_code=ed_code,
                answer=(
                    f"Insufficient retrieved evidence in {ed_code} to answer this question. "
                    "BibliaX only answers from verified biblical text and analytics in the loaded corpus; "
                    "no matching passages were found for those terms."
                ),
                evidence=[],
                citations=[],
                unverified_citations=[],
                analytics_context=analytics_note,
                insufficient_evidence=True,
                provider=self.provider.provider_name,
                model=self.provider.model_name,
            )

        messages = build_rag_messages(
            question,
            passages,
            edition_code=ed_code,
            analytics_context=analytics_note,
        )
        gen = await self.provider.generate(messages)
        check = verify_citations(gen.content, passages)

        answer = gen.content
        if check.unverified_citations:
            answer = (
                f"{answer}\n\n[Verification note: The following references could not be "
                f"confirmed against this turn's retrieved passages: {', '.join(check.unverified_citations)}]"
            )

        return RagResponse(
            question=question,
            edition_code=ed_code,
            answer=answer,
            evidence=passages,
            citations=check.verified_passages,
            unverified_citations=check.unverified_citations,
            analytics_context=analytics_note,
            insufficient_evidence=False,
            provider=gen.provider,
            model=gen.model,
        )

    async def stream_ask_events(
        self,
        db: Session,
        *,
        question: str,
        edition_code: str | None = None,
        book_code: str | None = None,
        chapter: int | None = None,
        mode: SearchMode = "hybrid",
        top_k: int | None = None,
    ) -> AsyncIterator[str]:
        """Yield Server-Sent Events (SSE) for retrieval evidence, tokens, and completion."""

        def _sse(event: str, data: dict[str, Any]) -> str:
            return f"event: {event}\ndata: {json.dumps(data)}\n\n"

        settings = get_settings()
        ed_code = (edition_code or settings.default_edition).strip().upper()

        if is_greeting_or_chitchat(question):
            yield _sse(
                "evidence",
                {
                    "edition_code": ed_code,
                    "provider": "bibliax-router",
                    "model": "intent-guard",
                    "analytics_context": None,
                    "evidence": [],
                },
            )
            yield _sse("token", {"text": _greeting_reply(ed_code)})
            yield _sse(
                "done",
                {
                    "insufficient_evidence": False,
                    "citations": [],
                    "unverified_citations": [],
                },
            )
            return

        try:
            ed_code, passages, analytics_note = self.retrieve_evidence(
                db,
                question=question,
                edition_code=ed_code,
                book_code=book_code,
                chapter=chapter,
                mode=mode,
                top_k=top_k,
            )
        except (LookupError, ValueError) as exc:
            yield _sse("error", {"detail": str(exc)})
            return

        sufficient = _has_sufficient_evidence(question, passages, analytics_note)
        visible_evidence = passages if sufficient else []

        serialized_evidence = [
            {
                "verse_id": p.verse_id,
                "edition_code": p.edition_code,
                "book_id": p.book_id,
                "book_code": p.book_code,
                "book_name": p.book_name,
                "chapter_number": p.chapter_number,
                "verse_number": p.verse_number,
                "verse_label": p.verse_label,
                "canonical_order": p.canonical_order,
                "text_display": p.text_display,
                "text_clean": p.text_clean,
                "semantic_score": p.semantic_score,
                "lexical_score": p.lexical_score,
                "combined_score": p.combined_score,
                "match_type": p.match_type,
                "citation": p.citation,
            }
            for p in visible_evidence
        ]

        yield _sse(
            "evidence",
            {
                "edition_code": ed_code,
                "provider": self.provider.provider_name,
                "model": self.provider.model_name,
                "analytics_context": analytics_note,
                "evidence": serialized_evidence,
            },
        )

        if not sufficient:
            msg = (
                f"Insufficient retrieved evidence in {ed_code} to answer this question. "
                "BibliaX only answers from verified biblical text and analytics in the loaded corpus; "
                "no matching passages were found for those terms."
            )
            yield _sse("token", {"text": msg})
            yield _sse(
                "done",
                {
                    "insufficient_evidence": True,
                    "citations": [],
                    "unverified_citations": [],
                },
            )
            return

        messages = build_rag_messages(
            question,
            passages,
            edition_code=ed_code,
            analytics_context=analytics_note,
        )

        accumulated: list[str] = []
        try:
            async for token in self.provider.stream_generate(messages):
                accumulated.append(token)
                yield _sse("token", {"text": token})
        except ProviderError as exc:
            yield _sse("error", {"detail": str(exc)})
            return

        full_text = "".join(accumulated)
        check = verify_citations(full_text, passages)
        if check.unverified_citations:
            note = (
                f"\n\n[Verification note: Unconfirmed references: "
                f"{', '.join(check.unverified_citations)}]"
            )
            yield _sse("token", {"text": note})

        yield _sse(
            "done",
            {
                "insufficient_evidence": False,
                "citations": [p.citation for p in check.verified_passages],
                "unverified_citations": check.unverified_citations,
            },
        )
