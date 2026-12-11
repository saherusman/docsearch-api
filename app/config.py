
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DB_HOST: str = "db"
    DB_PORT: int = 5432
    DB_NAME: str = "documents"
    DB_USER: str = "appuser"
    DB_PASSWORD_FILE: Path = Path("/run/secrets/db_password")

    DOCS_DIR: Path = Path("/app/docs")

    LOG_LEVEL: str = "INFO"
    QDRANT_URL: str = "http://qdrant:6333"

    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
