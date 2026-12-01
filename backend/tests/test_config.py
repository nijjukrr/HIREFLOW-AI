import pytest
from pydantic import ValidationError

from backend.app.core.config import Settings


def test_production_rejects_development_secret():
    with pytest.raises(ValidationError, match="Production requires an explicit"):
        Settings(app_env="production", secret_key="development-only-secret-key-change-me")


def test_production_accepts_explicit_secret():
    settings = Settings(
        app_env="production", secret_key="production-secret-that-is-not-the-development-default"
    )

    assert settings.app_env == "production"
