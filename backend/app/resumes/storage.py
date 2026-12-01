import os
from pathlib import Path

from backend.app.core.config import get_settings


class PrivateFileStorage:
    def __init__(self, root: str | Path | None = None):
        self.root = Path(root or get_settings().private_storage_root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        candidate = (self.root / key).resolve()
        if self.root not in candidate.parents:
            raise ValueError("Storage key escapes the private storage root")
        return candidate

    def save(self, key: str, content: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(content)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        path = self._path(key)
        path.unlink(missing_ok=True)

