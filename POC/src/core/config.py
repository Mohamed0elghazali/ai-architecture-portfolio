"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    APP_NAME: str = "Policy & Refund RAG Assistant"
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"

    # Auth
    JWT_SECRET_KEY: str = "change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60

    # LLM Factory
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    GROQ_FAST_MODEL: str = "openai/gpt-oss-20b"
    OLLAMA_BASE_URL: str = "http://host.docker.internal:11434"
    OLLAMA_MODEL: str = "qwen2.5:7b"
    OLLAMA_FAST_MODEL: str = "qwen3:0.6b"

    # Local Models (ONNX CPU INT8)
    EMBEDDING_MODEL_ID: str = "Xenova/multilingual-e5-small"
    EMBEDDING_ONNX_PATH: str = "./models/multilingual-e5-small-onnx"
    EMBEDDING_ONNX_FILE: str = "onnx/model_quantized.onnx"
    EMBEDDING_DIM: int = 384
    RERANKER_MODEL_ID: str = "Horizon-Labs/multilingual-reranker-small"
    RERANKER_ONNX_PATH: str = "./models/multilingual-reranker-small-onnx"
    RERANKER_ONNX_FILE: str = "onnx/model_quantized.onnx"

    # Memory Compaction
    MEMORY_MAX_TOKENS: int = 5000
    MEMORY_KEEP_RECENT_TURNS: int = 4

    # Postgres
    POSTGRES_HOST: str = "postgres"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "capstone_db"
    POSTGRES_USER: str = "capstone_user"
    POSTGRES_PASSWORD: str = "capstone_pass"

    # Qdrant
    QDRANT_HOST: str = "qdrant"
    QDRANT_PORT: int = 6333
    QDRANT_COLLECTION: str = "policy_documents"

    @property
    def postgres_dsn(self) -> str:
        """Build the PostgreSQL connection string."""
        return (
            f"postgresql+psycopg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
