from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    # Use localhost for local development; change to "db:5432" for Docker Compose
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/career_vault"
    db_echo: bool = False

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # OpenAI
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536

    # Ollama (local LLM)
    ollama_base_url: str | None = None
    ollama_model: str = "llama3.1:8b"


settings = Settings()
