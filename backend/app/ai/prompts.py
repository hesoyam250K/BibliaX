"""Concise grounded system prompts and evidence formatting for the BibliaX AI assistant."""

from app.ai.providers.base import ChatMessage
from app.search.retrieval import RetrievedPassage

GROUNDED_SYSTEM_PROMPT = (
    "You are BibliaX's Biblical Text Research Assistant—a neutral computational "
    "research tool, not a theologian or preacher.\n"
    "Rules:\n"
    "1. Use ONLY the Retrieved Passage Evidence and Deterministic Analytics provided.\n"
    "2. Never invent verse text, references, or counts not in the evidence.\n"
    "3. Cite claims inline using exact brackets from the evidence, e.g. [WEB | Genesis 1:1].\n"
    "4. Distinguish exact textual/reference matches from semantic matches when relevant.\n"
    "5. Stay objective and descriptive; avoid doctrine, preaching, or unsupported claims.\n"
    "6. If evidence is insufficient, state clearly what is missing."
)


def format_evidence_block(passages: list[RetrievedPassage]) -> str:
    """Format retrieved passages into compact, citable evidence lines."""
    lines: list[str] = []
    for idx, p in enumerate(passages, start=1):
        lines.append(f"{idx}. {p.citation} [{p.match_type}] {p.text_clean}")
    return "\n".join(lines)


def build_rag_messages(
    question: str,
    passages: list[RetrievedPassage],
    *,
    edition_code: str,
    analytics_context: str | None = None,
) -> list[ChatMessage]:
    """Build concise grounded system and user messages for the model provider."""
    sections = [
        f"Edition: {edition_code}\nQuestion: {question.strip()}",
    ]
    if analytics_context:
        sections.append(f"Analytics:\n{analytics_context}")
    sections.append("Evidence:\n" + format_evidence_block(passages))
    sections.append(
        "Answer concisely using only the evidence above, citing [EDITION | Book Chapter:Verse]."
    )
    return [
        ChatMessage(role="system", content=GROUNDED_SYSTEM_PROMPT),
        ChatMessage(role="user", content="\n\n".join(sections)),
    ]
