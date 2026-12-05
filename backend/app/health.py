from pathlib import Path

from redis import Redis
from sqlalchemy import text

from backend.app.core.config import get_settings
from backend.app.db.session import engine


def dependency_readiness() -> tuple[bool, dict[str, str]]:
    settings = get_settings()
    checks: dict[str, str] = {}
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "unavailable"
    try:
        Redis.from_url(settings.redis_url, socket_connect_timeout=0.5, socket_timeout=0.5).ping()
        checks["redis"] = "ok"
    except Exception:
        checks["redis"] = "unavailable"
    try:
        root = Path(settings.private_storage_root)
        root.mkdir(parents=True, exist_ok=True)
        checks["storage"] = "ok" if root.is_dir() else "unavailable"
    except OSError:
        checks["storage"] = "unavailable"
    return all(value == "ok" for value in checks.values()), checks
