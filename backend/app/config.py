from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str

    # Security
    ENCRYPTION_KEY: str
    SECRET_KEY: str

    # File Upload
    MAX_UPLOAD_SIZE: int = 50 * 1024 * 1024  # 50 MB
    UPLOAD_DIR: str = "uploads"

    # Evaluation
    MAX_DATASET_RECORDS: int = 10000
    PROGRESS_UPDATE_INTERVAL: int = 5  # seconds

    # LLM
    LLM_REQUEST_TIMEOUT: int = 60  # seconds
    MAX_RETRY_ATTEMPTS: int = 3

    # CORS
    FRONTEND_URL: str = "http://localhost:3000"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache()
def get_settings() -> Settings:
    return Settings()