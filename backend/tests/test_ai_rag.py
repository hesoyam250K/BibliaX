"""Tests for M5 RAG context building, citation verification, Ollama errors, and AI APIs."""

from collections.abc import AsyncIterator
from datetime import datetime, timezone

from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.ai.citations import verify_citations
from app.ai.prompts import build_rag_messages
from app.ai.providers.base import (
    ChatMessage,
    GenerationResult,
    ProviderHealth,
    ProviderUnavailableError,
)
from app.ai.providers.ollama import OllamaProvider
from app.ai.rag import ResearchAssistantService
from app.api.ai_routes import get_assistant_service, get_embedder
from app.db.base import Base
from app.db.models import Book, Chapter, Edition, Verse
from app.db.session import get_db
from app.main import create_app
from app.search.embeddings import embed_edition_verses
from tests.test_search_embeddings import DeterministicMockEmbedder


class FakeSuccessProvider:
    provider_name = "mock-ollama"
    model_name = "llama3.2"

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            provider=self.provider_name,
            base_url="http://localhost:11434",
            model=self.model_name,
            available=True,
            model_installed=True,
            available_models=["llama3.2:latest"],
        )

    async def generate(
        self, messages: list[ChatMessage], *, temperature: float = 0.1
    ) -> GenerationResult:
        _ = messages, temperature
        return GenerationResult(
            content=(
                "Genesis describes creation beginning with light [WEB | Genesis 1:1] "
                "and God speaking light into existence [WEB | Genesis 1:3]."
            ),
            provider=self.provider_name,
            model=self.model_name,
        )

    async def stream_generate(
        self, messages: list[ChatMessage], *, temperature: float = 0.1
    ) -> AsyncIterator[str]:
        _ = messages, temperature
        yield "Genesis describes creation "
        yield "[WEB | Genesis 1:1]."


class FakeOfflineProvider:
    provider_name = "ollama"
    model_name = "llama3.2"

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            provider="ollama",
            base_url="http://localhost:11434",
            model="llama3.2",
            available=False,
            model_installed=False,
            available_models=[],
            detail="Ollama is not reachable at http://localhost:11434.",
        )

    async def generate(
        self, messages: list[ChatMessage], *, temperature: float = 0.1
    ) -> GenerationResult:
        _ = messages, temperature
        raise ProviderUnavailableError("Ollama is unavailable at http://localhost:11434.")

    async def stream_generate(
        self, messages: list[ChatMessage], *, temperature: float = 0.1
    ) -> AsyncIterator[str]:
        _ = messages, temperature
        if False:
            yield ""
        raise ProviderUnavailableError("Ollama is unavailable at http://localhost:11434.")


@pytest.fixture()
def ai_api_env(tmp_path):
    db_file = tmp_path / "m5_ai.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _fk(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(engine)
    SessionCls = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    embedder = DeterministicMockEmbedder()
    with SessionCls() as db:
        ed = Edition(
            code="WEB",
            source_id="eng-web",
            name="World English Bible Test",
            language="eng",
            source_name="eBible.org",
            source_url="https://ebible.org",
            source_checksum="chk_web",
            license_type="Public Domain",
            versification="eng",
            imported_at=datetime.now(timezone.utc),
        )
        db.add(ed)
        db.flush()

        gen = Book(edition_id=ed.id, code="GEN", book_order=1, name="Genesis", section="OT", chapter_count=1, verse_count=2)
        db.add(gen)
        db.flush()

        g1 = Chapter(edition_id=ed.id, book_id=gen.id, chapter_number=1, chapter_label="1", verse_count=2)
        db.add(g1)
        db.flush()

        db.add_all([
            Verse(
                edition_id=ed.id, book_id=gen.id, chapter_id=g1.id,
                chapter_number=1, verse_number=1, verse_label="1", canonical_order=1,
                text_display="In the beginning, God created the heavens and the earth.",
                text_clean="In the beginning, God created the heavens and the earth.",
                raw_usfm="In the beginning, God created the heavens and the earth.",
            ),
            Verse(
                edition_id=ed.id, book_id=gen.id, chapter_id=g1.id,
                chapter_number=1, verse_number=3, verse_label="3", canonical_order=2,
                text_display="God said, Let there be light, and there was light.",
                text_clean="God said, Let there be light, and there was light.",
                raw_usfm="God said, Let there be light, and there was light.",
            ),
        ])
        db.commit()
        embed_edition_verses(db, edition_code="WEB", embedder=embedder)

    yield SessionCls, embedder
    engine.dispose()


def test_rag_prompt_and_citation_verification(ai_api_env):
    SessionCls, embedder = ai_api_env
    service = ResearchAssistantService(provider=FakeSuccessProvider(), embedder=embedder)
    with SessionCls() as db:
        _ed, passages, _note = service.retrieve_evidence(
            db, question="creation and light", edition_code="WEB"
        )
    msgs = build_rag_messages("creation and light", passages, edition_code="WEB")
    assert len(msgs) == 2
    assert "[WEB | Genesis 1:1]" in msgs[1].content
    assert "[hybrid]" in msgs[1].content

    check = verify_citations(
        "Cited [WEB | Genesis 1:1, 3] and Genesis 1:3 and fabricated [WEB | Revelation 22:99].",
        passages,
    )
    assert len(check.verified_passages) == 2
    assert {p.verse_label for p in check.verified_passages} == {"1", "3"}
    assert check.unverified_citations == ["[WEB | Revelation 22:99]"]


@pytest.mark.anyio
async def test_greeting_and_insufficient_retrieval_guardrails(ai_api_env):
    SessionCls, embedder = ai_api_env
    service = ResearchAssistantService(provider=FakeOfflineProvider(), embedder=embedder)
    with SessionCls() as db:
        # Greeting returns immediately even when Ollama is offline
        greet = await service.ask(db, question="Hello, how are you?", edition_code="WEB")
        assert greet.insufficient_evidence is False
        assert greet.evidence == []
        assert greet.provider == "bibliax-router"
        assert "Genesis 1:1-3" in greet.answer

        # Out-of-corpus query triggers insufficient evidence without calling LLM
        out = await service.ask(
            db,
            question="Explain quantum computing and Python 3.14.",
            edition_code="WEB",
        )
        assert out.insufficient_evidence is True
        assert out.evidence == []
        assert "Insufficient retrieved evidence" in out.answer


@pytest.mark.anyio
async def test_insufficient_retrieval_returns_honest_notice(ai_api_env):
    SessionCls, embedder = ai_api_env
    service = ResearchAssistantService(provider=FakeSuccessProvider(), embedder=embedder)
    with SessionCls() as db:
        res = await service.ask(
            db,
            question="quantum entanglement terminology",
            edition_code="WEB",
            mode="lexical",
        )
    assert res.insufficient_evidence is True
    assert res.evidence == []
    assert "Insufficient retrieved evidence" in res.answer


@pytest.mark.anyio
async def test_ollama_provider_handles_unreachable_host():
    # Port 65432 on localhost is closed/refuses immediately or times out -> ProviderUnavailableError
    provider = OllamaProvider(base_url="http://127.0.0.1:65432", model="llama3.2", timeout_seconds=0.5)
    health = await provider.health_check()
    assert health.available is False
    assert health.detail is not None

    with pytest.raises(ProviderUnavailableError):
        await provider.generate([ChatMessage(role="user", content="hello")])


def test_ai_and_search_api_endpoints_and_offline_handling(ai_api_env):
    SessionCls, embedder = ai_api_env
    app = create_app()

    def override_db():
        with SessionCls() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_embedder] = lambda: embedder
    app.dependency_overrides[get_assistant_service] = lambda: ResearchAssistantService(
        provider=FakeSuccessProvider(), embedder=embedder
    )

    with TestClient(app) as client:
        # Semantic search
        s_resp = client.get("/api/v1/search/semantic?q=light+creation&edition=WEB")
        assert s_resp.status_code == 200
        assert s_resp.json()["total"] >= 1

        # Embeddings status & idempotent generate
        st = client.get("/api/v1/embeddings/status?edition=WEB")
        assert st.status_code == 200
        assert st.json()["coverage_percent"] == 100.0

        gen = client.post("/api/v1/embeddings/generate", json={"edition": "WEB"})
        assert gen.status_code == 200
        assert gen.json()["embedded_new"] == 0
        assert gen.json()["skipped_existing"] == 2

        # AI health & grounded ask
        h = client.get("/api/v1/ai/health")
        assert h.status_code == 200
        assert h.json()["available"] is True

        ask = client.post(
            "/api/v1/ai/ask",
            json={"question": "How many times does 'beginning' appear in creation?", "edition": "WEB"},
        )
        assert ask.status_code == 200
        body = ask.json()
        assert body["insufficient_evidence"] is False
        assert len(body["citations"]) >= 1
        assert "1 occurrences" in (body["analytics_context"] or "")

        # SSE streaming
        stream_resp = client.post(
            "/api/v1/ai/ask/stream",
            json={"question": "What does Genesis say about light?", "edition": "WEB"},
        )
        assert stream_resp.status_code == 200
        assert "event: evidence" in stream_resp.text
        assert "event: token" in stream_resp.text
        assert "event: done" in stream_resp.text

        # Validation error cases
        assert client.get("/api/v1/search/semantic?q=light&chapter=1").status_code == 422
        assert client.post("/api/v1/ai/ask", json={"question": "x"}).status_code == 422
        assert client.get("/api/v1/embeddings/status?edition=NOPE").status_code == 404

    # Test Ollama unavailable scenario (503 + SSE error event)
    app.dependency_overrides[get_assistant_service] = lambda: ResearchAssistantService(
        provider=FakeOfflineProvider(), embedder=embedder
    )
    with TestClient(app) as client:
        h_off = client.get("/api/v1/ai/health")
        assert h_off.status_code == 200
        assert h_off.json()["available"] is False

        ask_off = client.post(
            "/api/v1/ai/ask",
            json={"question": "What does Genesis say about light?", "edition": "WEB"},
        )
        assert ask_off.status_code == 503

        stream_off = client.post(
            "/api/v1/ai/ask/stream",
            json={"question": "What does Genesis say about light?", "edition": "WEB"},
        )
        assert stream_off.status_code == 200
        assert "event: evidence" in stream_off.text
        assert "event: error" in stream_off.text

    app.dependency_overrides.clear()
