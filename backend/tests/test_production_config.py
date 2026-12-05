import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend.app.core.config import Settings
from backend.app.db import session as session_module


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
            database_url="postgresql+psycopg://user:password@db/app",
            cors_origins=["https://app.example.com"],
            trusted_hosts=["app.example.com"],
        )


def test_smtp_enabled_requires_host():
    with pytest.raises(ValidationError, match="SMTP_HOST"):
        Settings(_env_file=None, smtp_enabled=True, smtp_host="")


def production_settings(**overrides):
    values = {
        "app_env": "production",
        "secret_key": "x" * 32,
        "frontend_base_url": "https://app.example.com",
        "cors_origins": ["https://app.example.com"],
        "trusted_hosts": ["app.example.com"],
        "database_url": "postgresql+psycopg://user:password@db/app",
        "redis_url": "redis://redis:6379/0",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_production_rejects_wildcard_or_malformed_trusted_hosts():
    with pytest.raises(ValidationError, match="TRUSTED_HOSTS"):
        production_settings(trusted_hosts=["*"])
    with pytest.raises(ValidationError, match="TRUSTED_HOSTS"):
        production_settings(trusted_hosts=["https://app.example.com/path"])


def test_trusted_host_middleware_allows_configured_host_and_rejects_other():
    application = FastAPI()
    application.add_middleware(
        TrustedHostMiddleware, allowed_hosts=production_settings().trusted_hosts
    )
    application.get("/")(lambda: {"ok": True})
    client = TestClient(application)
    assert client.get("/", headers={"host": "app.example.com"}).status_code == 200
    assert client.get("/", headers={"host": "attacker.example"}).status_code == 400


def test_pool_settings_reach_engine_and_sqlite_omits_queue_pool_options(monkeypatch):
    captured = []

    def fake_create_engine(url, **options):
        captured.append((url, options))
        return object()

    monkeypatch.setattr(session_module, "create_engine", fake_create_engine)
    monkeypatch.setattr(
        session_module,
        "get_settings",
        lambda: production_settings(db_pool_size=7, db_max_overflow=9),
    )
    session_module.create_application_engine()
    assert captured[-1][1]["pool_size"] == 7
    assert captured[-1][1]["max_overflow"] == 9

    monkeypatch.setattr(
        session_module,
        "get_settings",
        lambda: Settings(_env_file=None, database_url="sqlite://"),
    )
    session_module.create_application_engine()
    assert "pool_size" not in captured[-1][1]
    assert "max_overflow" not in captured[-1][1]
