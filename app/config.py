from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Always load .env from project root (parent of app/), not relative to CWD
_PROJECT_ROOT = Path(__file__).resolve().parents[1]
_ENV_FILE = _PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    APP_NAME: str = "Edu Curriculum Agent"
    PORT: int = 8090
    DEBUG: bool = False
    HOST: str = "127.0.0.1"

    OPEN_AI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    DATABASE_URL: str = ""

    QDRANT_URL: str = "http://localhost:6333"
    # Set FORCE_INGEST=1 after changing data/corpus to rebuild Qdrant embeddings
    FORCE_INGEST: bool = False

    MCP_API_KEY: str = ""
    MCP_PORT: int = 9091

    # Optional Langfuse — leave empty to disable tracing
    LANGFUSE_PUBLIC_KEY: str = ""
    LANGFUSE_SECRET_KEY: str = ""
    LANGFUSE_HOST: str = "https://cloud.langfuse.com"

    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
