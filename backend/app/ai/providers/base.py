"""Provider-agnostic LLM interface and structured error types."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True)
class ChatMessage:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class ProviderHealth:
    provider: str
    base_url: str
    model: str
    available: bool
    model_installed: bool
    available_models: list[str]
    detail: str | None = None


@dataclass(frozen=True)
class GenerationResult:
    content: str
    provider: str
    model: str


class ProviderError(RuntimeError):
    """Base error for AI model provider failures."""


class ProviderUnavailableError(ProviderError):
    """Raised when the configured AI provider cannot be reached."""


class ProviderTimeoutError(ProviderError):
    """Raised when an AI provider request exceeds its timeout."""


class ProviderResponseError(ProviderError):
    """Raised when the provider returns an error or missing model response."""


class LLMProvider(Protocol):
    """Protocol implemented by local or external LLM model providers."""

    provider_name: str
    model_name: str

    async def health_check(self) -> ProviderHealth:
        ...

    async def generate(
        self, messages: list[ChatMessage], *, temperature: float = 0.1
    ) -> GenerationResult:
        ...

    def stream_generate(
        self, messages: list[ChatMessage], *, temperature: float = 0.1
    ) -> AsyncIterator[str]:
        ...
