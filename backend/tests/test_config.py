import pytest
from pydantic import ValidationError

from backend.app.core.config import Settings


def test_production_rejects_development_secret():
    with pytest.raises(ValidationError, match="non-default SECRET_KEY"):
        Settings(app_env="production", secret_key="development-only-secret-key-change-me")


def test_production_accepts_explicit_secret():
    settings = Settings(
        _env_file=None,
        app_env="production",
        secret_key="production-secret-that-is-not-the-development-default",
        frontend_base_url="https://app.example.com",
        cors_origins=["https://app.example.com"],
        trusted_hosts=["app.example.com"],
        database_url="postgresql+psycopg://user:password@db/hireflow",
        redis_url="redis://redis:6379/0",
    )

    assert settings.app_env == "production"
