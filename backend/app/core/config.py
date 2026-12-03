from pathlib import Path
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Application runtime configuration loaded from environment or .env."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_debug: bool = True
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    database_url: str = (
        "postgresql+psycopg://bibliax:bibliax_dev_password@localhost:5432/bibliax"
    )

    data_raw_dir: str = str(ROOT_DIR / "data" / "raw")
    data_processed_dir: str = str(ROOT_DIR / "data" / "processed")
    default_edition: str = "WEB"

    # Embeddings & Retrieval
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dimension: int = 384
    embedding_batch_size: int = 128
    rag_default_top_k: int = 6
    rag_min_semantic_score: float = 0.64

    # AI Provider (Ollama Local Default)
    ai_provider: str = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"
    ollama_connect_timeout_seconds: float = 10.0
    ollama_timeout_seconds: float = 180.0
    ollama_num_predict: int = 320

    @property
    def resolved_data_raw_dir(self) -> Path:
        p = Path(self.data_raw_dir)
        return p if p.is_absolute() else (ROOT_DIR / p).resolve()

    @property
    def resolved_data_processed_dir(self) -> Path:
        p = Path(self.data_processed_dir)
        return p if p.is_absolute() else (ROOT_DIR / p).resolve()

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
