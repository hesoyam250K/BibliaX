"""Grounded system prompts and evidence formatting for the BibliaX AI assistant."""

from app.ai.providers.base import ChatMessage
from app.search.retrieval import RetrievedPassage

GROUNDED_SYSTEM_PROMPT = """You are the BibliaX Biblical Text Research Assistant.
BibliaX is an open-source computational biblical research platform, NOT a theological authority, preacher, or doctrinal interpreter.

Strict rules you must always obey:
1. Answer ONLY using the Retrieved Passage Evidence and Deterministic Analytics Context supplied in the prompt.
2. Never invent, extrapolate, or recall from memory any verse text, scripture reference, or statistical count not present in the provided evidence.
3. Cite every factual or textual statement inline using the exact bracket format shown in the evidence: [EDITION | Book Chapter:Verse], for example [WEB | Genesis 1:1].
4. Distinguish clearly between exact word/lexical matches (labeled match=lexical or match=hybrid) and conceptual/semantic similarities (labeled match=semantic).
5. Maintain an objective, descriptive, academic tone. Do not preach, give devotional advice, or state religious doctrine as established fact.
6. Do not claim a passage states something it does not explicitly say.
7. If the retrieved evidence does not sufficiently answer the question, explicitly state what is missing or indeterminate rather than guessing.
"""


def format_evidence_block(passages: list[RetrievedPassage]) -> str:
    """Format retrieved passages into numbered, citable evidence blocks."""
    lines: list[str] = []
    for idx, p in enumerate(passages, start=1):
        scores: list[str] = [f"match={p.match_type}"]
        if p.semantic_score is not None:
            scores.append(f"semantic={p.semantic_score:.3f}")
        if p.lexical_score is not None:
            scores.append(f"lexical={p.lexical_score:.3f}")
        meta = ", ".join(scores)
        lines.append(f"{idx}. {p.citation} ({meta})\n   \"{p.text_clean}\"")
    return "\n".join(lines)


def build_rag_messages(
    question: str,
    passages: list[RetrievedPassage],
    *,
    edition_code: str,
    analytics_context: str | None = None,
) -> list[ChatMessage]:
    """Build grounded system and user messages for the model provider."""
    sections = [
        f"Active Bible Edition: {edition_code}",
        f"Research Question: {question.strip()}",
    ]
    if analytics_context:
        sections.append(f"Deterministic Analytics Context:\n{analytics_context}")
    sections.append(
        "Retrieved Passage Evidence:\n" + format_evidence_block(passages)
    )
    sections.append(
        "Instructions: Synthesize a concise, objective textual answer grounded strictly "
        "in the evidence above, citing exact references in [EDITION | Book Chapter:Verse] format."
    )
    return [
        ChatMessage(role="system", content=GROUNDED_SYSTEM_PROMPT),
        ChatMessage(role="user", content="\n\n".join(sections)),
    ]
