"""File storage for files users upload (avatars now; photos and more later).

The rest of the backend uses only `FileStorage`, so the place files live is a matter of
configuration: a directory on the server now (`LocalFileStorage`, inside the backed-up
data directory), an S3-compatible bucket later (Backlog: "Object storage for files").
Keys are relative names such as "avatars/<token>.webp", never paths from users.
"""

import re
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings

# Letters, digits, "-", "_" and ".", in folders separated by "/": no "..", no absolute paths.
_KEY_PATTERN = re.compile(r"^[A-Za-z0-9_-]+(/[A-Za-z0-9_-]+)*(\.[A-Za-z0-9]+)?$")


class FileStorage(Protocol):
    def save(self, key: str, data: bytes) -> None: ...

    def load(self, key: str) -> bytes | None:
        """The file's bytes, or None if there is no such file."""
        ...

    def delete(self, key: str) -> None:
        """Remove the file; nothing happens if it does not exist."""
        ...


def check_key(key: str) -> str:
    if not _KEY_PATTERN.match(key):
        raise ValueError(f"Invalid storage key: {key!r}")
    return key


class LocalFileStorage:
    """Files in a directory on the server's disk."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, key: str) -> Path:
        return self.root / check_key(key)

    def save(self, key: str, data: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        # Write to a temporary file first, so a reader never sees half a file.
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_bytes(data)
        temporary.replace(path)

    def load(self, key: str) -> bytes | None:
        path = self._path(key)
        return path.read_bytes() if path.is_file() else None

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)


@lru_cache
def get_storage() -> FileStorage:
    """FastAPI dependency and helper: the configured storage."""
    return LocalFileStorage(get_settings().storage_dir)
