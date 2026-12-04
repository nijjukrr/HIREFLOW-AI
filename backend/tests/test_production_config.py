import pytest
from pydantic import ValidationError

from backend.app.core.config import Settings


def test_production_rejects_default_or_short_secret(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(
            _env_file=None,
            app_env="production",
            frontend_base_url="https://app.example.com",
        )

    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(
            _env_file=None,
            app_env="production",
            secret_key="too-short-secret",
            frontend_base_url="https://app.example.com",
        )


def test_production_requires_https_frontend_url():
    with pytest.raises(ValidationError, match="https://"):
        Settings(
            _env_file=None,
            app_env="production",
            secret_key="x" * 32,
            frontend_base_url="http://app.example.com",
        )


def test_smtp_enabled_requires_host():
    with pytest.raises(ValidationError, match="SMTP_HOST"):
        Settings(_env_file=None, smtp_enabled=True, smtp_host="")
