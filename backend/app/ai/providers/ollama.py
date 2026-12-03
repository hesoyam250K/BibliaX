"""Ollama local LLM provider implementation over HTTP."""

from collections.abc import AsyncIterator
import json

import httpx

from app.ai.providers.base import (
    ChatMessage,
    GenerationResult,
    ProviderHealth,
    ProviderResponseError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.core.config import get_settings


def _model_matches(configured: str, available: list[str]) -> bool:
    if configured in available:
        return True
    if ":" not in configured and f"{configured}:latest" in available:
        return True
    base = configured.split(":", 1)[0]
    return any(m == base or m.startswith(f"{base}:") for m in available)


class OllamaProvider:
    """Async HTTP client for local Ollama inference."""

    provider_name = "ollama"

    def __init__(
        self,
        *,
        base_url: str | None = None,
        model: str | None = None,
        connect_timeout_seconds: float | None = None,
        timeout_seconds: float | None = None,
        num_predict: int | None = None,
    ) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model_name = model or settings.ollama_model
        self.connect_timeout_seconds = (
            connect_timeout_seconds
            if connect_timeout_seconds is not None
            else settings.ollama_connect_timeout_seconds
        )
        self.timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.ollama_timeout_seconds
        )
        self.num_predict = (
            num_predict if num_predict is not None else settings.ollama_num_predict
        )

    def _build_timeout(self) -> httpx.Timeout:
        return httpx.Timeout(
            connect=self.connect_timeout_seconds,
            read=self.timeout_seconds,
            write=10.0,
            pool=10.0,
        )

    async def health_check(self) -> ProviderHealth:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                resp.raise_for_status()
                payload = resp.json()
        except (httpx.ConnectError, httpx.ConnectTimeout):
            return ProviderHealth(
                provider=self.provider_name,
                base_url=self.base_url,
                model=self.model_name,
                available=False,
                model_installed=False,
                available_models=[],
                detail=(
                    f"Ollama is not reachable at {self.base_url}. "
                    "Start Ollama locally (e.g. `ollama serve`)."
                ),
            )
        except httpx.TimeoutException:
            return ProviderHealth(
                provider=self.provider_name,
                base_url=self.base_url,
                model=self.model_name,
                available=False,
                model_installed=False,
                available_models=[],
                detail=f"Timed out checking Ollama at {self.base_url}.",
            )
        except httpx.HTTPError as exc:
            return ProviderHealth(
                provider=self.provider_name,
                base_url=self.base_url,
                model=self.model_name,
                available=False,
                model_installed=False,
                available_models=[],
                detail=f"Ollama health check failed: {exc}",
            )

        models = [
            str(item.get("name", ""))
            for item in payload.get("models", [])
            if item.get("name")
        ]
        installed = _model_matches(self.model_name, models)
        detail = (
            None
            if installed
            else (
                f"Ollama is running, but model '{self.model_name}' is not installed. "
                f"Pull it with `ollama pull {self.model_name}`."
            )
        )
        return ProviderHealth(
            provider=self.provider_name,
            base_url=self.base_url,
            model=self.model_name,
            available=True,
            model_installed=installed,
            available_models=models,
            detail=detail,
        )

    async def generate(
        self, messages: list[ChatMessage], *, temperature: float = 0.1
    ) -> GenerationResult:
        body = {
            "model": self.model_name,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "keep_alive": "15m",
            "options": {
                "temperature": temperature,
                "num_predict": self.num_predict,
            },
        }
        try:
            async with httpx.AsyncClient(timeout=self._build_timeout()) as client:
                resp = await client.post(f"{self.base_url}/api/chat", json=body)
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise ProviderUnavailableError(
                f"Ollama is unavailable at {self.base_url}. Start Ollama and try again."
            ) from exc
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(
                f"Ollama request timed out after {self.timeout_seconds}s."
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderResponseError(f"Ollama transport error: {exc}") from exc

        if resp.status_code >= 400:
            detail = resp.text
            try:
                err_json = resp.json()
                if isinstance(err_json, dict) and err_json.get("error"):
                    detail = str(err_json["error"])
            except ValueError:
                pass
            raise ProviderResponseError(
                f"Ollama returned HTTP {resp.status_code}: {detail}"
            )

        data = resp.json()
        content = str(data.get("message", {}).get("content", "")).strip()
        if not content:
            raise ProviderResponseError("Ollama returned an empty message.")
        return GenerationResult(
            content=content,
            provider=self.provider_name,
            model=self.model_name,
        )

    async def stream_generate(
        self, messages: list[ChatMessage], *, temperature: float = 0.1
    ) -> AsyncIterator[str]:
        body = {
            "model": self.model_name,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": True,
            "keep_alive": "15m",
            "options": {
                "temperature": temperature,
                "num_predict": self.num_predict,
            },
        }
        try:
            async with httpx.AsyncClient(timeout=self._build_timeout()) as client:
                async with client.stream(
                    "POST", f"{self.base_url}/api/chat", json=body
                ) as resp:
                    if resp.status_code >= 400:
                        raw_err = (await resp.aread()).decode("utf-8", errors="replace")
                        raise ProviderResponseError(
                            f"Ollama returned HTTP {resp.status_code}: {raw_err}"
                        )
                    async for line in resp.aiter_lines():
                        if not line.strip():
                            continue
                        chunk = json.loads(line)
                        if chunk.get("error"):
                            raise ProviderResponseError(str(chunk["error"]))
                        token = str(chunk.get("message", {}).get("content", ""))
                        if token:
                            yield token
                        if chunk.get("done"):
                            break
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise ProviderUnavailableError(
                f"Ollama is unavailable at {self.base_url}. Start Ollama and try again."
            ) from exc
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(
                f"Ollama streaming timed out after {self.timeout_seconds}s."
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderResponseError(f"Ollama streaming error: {exc}") from exc
