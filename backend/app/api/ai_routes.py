from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.ai.providers.base import (
    ProviderError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.ai.rag import ResearchAssistantService
from app.api.ai_schemas import (
    AiAskRequest,
    AiAskResponse,
    AiHealthResponse,
    EmbeddingGenerateRequest,
    EmbeddingGenerateResponse,
    EmbeddingStatusResponse,
    RetrievedPassageSchema,
    SemanticSearchResponse,
)
from app.core.config import get_settings
from app.db.session import get_db
from app.search.embeddings import (
    EmbeddingProvider,
    SentenceTransformerEmbedder,
    embed_edition_verses,
    get_embedding_status,
)
from app.search.retrieval import retrieve_passages

router = APIRouter(prefix="/api/v1", tags=["bibliax-ai-search"])


def get_embedder() -> EmbeddingProvider:
    return SentenceTransformerEmbedder()


def get_assistant_service(
    embedder: EmbeddingProvider = Depends(get_embedder),
) -> ResearchAssistantService:
    return ResearchAssistantService(embedder=embedder)


@router.get("/search/semantic", response_model=SemanticSearchResponse)
def semantic_search(
    q: str = Query(..., min_length=1, max_length=300),
    edition: str | None = Query(default=None, min_length=1, max_length=32),
    book_code: str | None = Query(default=None, min_length=2, max_length=16),
    chapter: int | None = Query(default=None, ge=1),
    mode: Literal["hybrid", "semantic", "lexical"] = Query(default="hybrid"),
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    embedder: EmbeddingProvider = Depends(get_embedder),
) -> SemanticSearchResponse:
    """Search passages using pgvector similarity, PostgreSQL FTS, or hybrid RRF."""
    settings = get_settings()
    ed_code = (edition or settings.default_edition).strip().upper()
    try:
        passages = retrieve_passages(
            db,
            query=q,
            edition_code=ed_code,
            book_code=book_code,
            chapter=chapter,
            mode=mode,
            limit=limit,
            embedder=embedder,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return SemanticSearchResponse(
        query=q.strip(),
        edition_code=ed_code,
        book_code=book_code.strip().upper() if book_code else None,
        chapter=chapter,
        mode=mode,
        total=len(passages),
        items=[RetrievedPassageSchema.model_validate(p) for p in passages],
    )


@router.get("/embeddings/status", response_model=EmbeddingStatusResponse)
def embeddings_status(
    edition: str | None = Query(default=None, min_length=1, max_length=32),
    db: Session = Depends(get_db),
    embedder: EmbeddingProvider = Depends(get_embedder),
) -> EmbeddingStatusResponse:
    """Report embedding coverage for an ingested Bible edition."""
    try:
        status = get_embedding_status(
            db, edition_code=edition, model_name=embedder.model_name
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return EmbeddingStatusResponse(
        edition_code=status.edition_code,
        model_name=status.model_name,
        dimension=status.dimension,
        total_verses=status.total_verses,
        embeddable_verses=status.embeddable_verses,
        embedded_verses=status.embedded_verses,
        coverage_percent=status.coverage_percent,
    )


@router.post("/embeddings/generate", response_model=EmbeddingGenerateResponse)
def generate_embeddings(
    payload: EmbeddingGenerateRequest,
    db: Session = Depends(get_db),
    embedder: EmbeddingProvider = Depends(get_embedder),
) -> EmbeddingGenerateResponse:
    """Idempotently generate pgvector embeddings for pending verses in an edition."""
    try:
        report = embed_edition_verses(
            db,
            edition_code=payload.edition,
            embedder=embedder,
            batch_size=payload.batch_size,
            max_verses=payload.max_verses,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return EmbeddingGenerateResponse(**report.to_dict())


@router.get("/ai/health", response_model=AiHealthResponse)
async def ai_health(
    service: ResearchAssistantService = Depends(get_assistant_service),
) -> AiHealthResponse:
    """Check availability and model status of the configured AI provider."""
    health = await service.provider.health_check()
    return AiHealthResponse(
        provider=health.provider,
        base_url=health.base_url,
        model=health.model,
        available=health.available,
        model_installed=health.model_installed,
        available_models=health.available_models,
        detail=health.detail,
    )


@router.post("/ai/ask", response_model=AiAskResponse)
async def ai_ask(
    payload: AiAskRequest,
    db: Session = Depends(get_db),
    service: ResearchAssistantService = Depends(get_assistant_service),
) -> AiAskResponse:
    """Answer a biblical research question grounded in retrieved scripture passages."""
    try:
        result = await service.ask(
            db,
            question=payload.question,
            edition_code=payload.edition,
            book_code=payload.book_code,
            chapter=payload.chapter,
            mode=payload.mode,
            top_k=payload.top_k,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ProviderUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ProviderTimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return AiAskResponse(
        question=result.question,
        edition_code=result.edition_code,
        answer=result.answer,
        evidence=[RetrievedPassageSchema.model_validate(p) for p in result.evidence],
        citations=[RetrievedPassageSchema.model_validate(p) for p in result.citations],
        unverified_citations=result.unverified_citations,
        analytics_context=result.analytics_context,
        insufficient_evidence=result.insufficient_evidence,
        provider=result.provider,
        model=result.model,
    )


@router.post("/ai/ask/stream")
async def ai_ask_stream(
    payload: AiAskRequest,
    db: Session = Depends(get_db),
    service: ResearchAssistantService = Depends(get_assistant_service),
) -> StreamingResponse:
    """Stream retrieval evidence and grounded AI tokens over Server-Sent Events."""
    return StreamingResponse(
        service.stream_ask_events(
            db,
            question=payload.question,
            edition_code=payload.edition,
            book_code=payload.book_code,
            chapter=payload.chapter,
            mode=payload.mode,
            top_k=payload.top_k,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
