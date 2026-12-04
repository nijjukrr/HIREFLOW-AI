from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "HireFlow AI"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    secret_key: str = "development-only-secret-key-change-me"
    access_token_expire_minutes: int = 30
    candidate_session_expire_minutes: int = Field(default=30, ge=5, le=240)
    candidate_exchange_rate_limit: int = Field(default=10, ge=1, le=1_000)
    candidate_exchange_rate_window_seconds: int = Field(default=60, ge=1, le=3_600)
    frontend_base_url: str = "http://localhost:5173"
    database_url: str = "sqlite:///./hireflow.db"
    redis_url: str = "redis://localhost:6379/0"
    private_storage_root: str = "./private-storage"
    max_resume_size_bytes: int = 10 * 1024 * 1024
    max_resume_pages: int = 100
    max_docx_uncompressed_bytes: int = 50 * 1024 * 1024
    ocr_enabled: bool = False
    ocr_min_chars_per_page: int = Field(default=20, ge=1, le=1_000)
    ocr_language: str = "eng"
    ocr_dpi: int = Field(default=150, ge=72, le=600)
    resume_max_attempts: int = 3
    max_audio_size_bytes: int = 25 * 1024 * 1024
    max_audio_duration_seconds: float = 1800.0
    audio_max_attempts: int = 3
    transcription_model: str = "openai/whisper-tiny"
    transcription_device: str = "cpu"
    task_always_eager: bool = False
    embedding_provider: Literal["bge", "minilm", "hash"] = "bge"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_device: str = "cpu"
    gemini_enabled: bool = False
    gemini_api_key: str = ""
    gemini_model: str = ""
    gemini_timeout_seconds: int = Field(default=30, ge=1, le=120)
    gemini_max_output_tokens: int = Field(default=2048, ge=128, le=8192)
    smtp_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = "noreply@hireflow.local"
    smtp_use_tls: bool = True
    smtp_timeout_seconds: int = Field(default=15, ge=1, le=120)
    notification_max_attempts: int = Field(default=3, ge=1, le=10)
    db_pool_size: int = Field(default=10, ge=1, le=100)
    db_max_overflow: int = Field(default=20, ge=0, le=200)
    trusted_hosts: list[str] = Field(default_factory=lambda: ["localhost", "127.0.0.1"])
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    @field_validator("embedding_model", "embedding_device", "ocr_language")
    @classmethod
    def validate_embedding_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Embedding model and device settings cannot be empty")
        return value

    @model_validator(mode="after")
    def validate_gemini_configuration(self) -> "Settings":
        if self.gemini_enabled and not self.gemini_model.strip():
            raise ValueError("GEMINI_MODEL is required when Gemini is enabled")
        return self

    @model_validator(mode="after")
    def reject_default_production_secret(self) -> "Settings":
        env = self.app_env.casefold()
        if env in {"production", "staging"}:
            if (
                self.secret_key == "development-only-secret-key-change-me"
                or len(self.secret_key.strip()) < 32
            ):
                raise ValueError(
                    "Production and staging require a non-default SECRET_KEY of at least 32 chars"
                )
        if env == "production" and not self.frontend_base_url.startswith("https://"):
            raise ValueError("Production FRONTEND_BASE_URL must use https://")
        if self.smtp_enabled and not self.smtp_host.strip():
            raise ValueError("SMTP_HOST is required when SMTP_ENABLED is true")
        return self

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_origins(cls, value: object) -> object:
        if isinstance(value, str) and not value.startswith("["):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()

