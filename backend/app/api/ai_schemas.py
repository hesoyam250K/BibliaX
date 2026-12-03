from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class RetrievedPassageSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    verse_id: int
    edition_code: str
    book_id: int
    book_code: str
    book_name: str
    chapter_number: int
    verse_number: int
    verse_label: str
    canonical_order: int
    text_display: str
    text_clean: str
    semantic_score: float | None = None
    lexical_score: float | None = None
    combined_score: float
    match_type: Literal["reference", "hybrid", "semantic", "lexical"]
    citation: str


class SemanticSearchResponse(BaseModel):
    query: str
    edition_code: str
    book_code: str | None
    chapter: int | None
    mode: Literal["hybrid", "semantic", "lexical"]
    total: int
    items: list[RetrievedPassageSchema]


class EmbeddingStatusResponse(BaseModel):
    edition_code: str
    model_name: str
    dimension: int
    total_verses: int
    embeddable_verses: int
    embedded_verses: int
    coverage_percent: float


class EmbeddingGenerateRequest(BaseModel):
    edition: str | None = Field(default=None, min_length=1, max_length=32)
    batch_size: int = Field(default=128, ge=1, le=512)
    max_verses: int | None = Field(default=None, ge=1)


class EmbeddingGenerateResponse(BaseModel):
    edition_code: str
    model_name: str
    dimension: int
    total_verses: int
    embeddable_verses: int
    embedded_new: int
    updated_existing: int
    skipped_existing: int
    skipped_empty: int
    duration_seconds: float


class AiHealthResponse(BaseModel):
    provider: str
    base_url: str
    model: str
    available: bool
    model_installed: bool
    available_models: list[str]
    detail: str | None = None


class AiAskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)
    edition: str | None = Field(default=None, min_length=1, max_length=32)
    book_code: str | None = Field(default=None, min_length=2, max_length=16)
    chapter: int | None = Field(default=None, ge=1)
    mode: Literal["hybrid", "semantic", "lexical"] = "hybrid"
    top_k: int | None = Field(default=None, ge=1, le=20)


class AiAskResponse(BaseModel):
    question: str
    edition_code: str
    answer: str
    evidence: list[RetrievedPassageSchema]
    citations: list[RetrievedPassageSchema]
    unverified_citations: list[str]
    analytics_context: str | None = None
    insufficient_evidence: bool
    provider: str
    model: str
