"""The local file storage."""

from pathlib import Path

import pytest

from app.core.storage import LocalFileStorage, check_key


def test_save_load_delete(tmp_path: Path) -> None:
    storage = LocalFileStorage(tmp_path)

    storage.save("avatars/abc.webp", b"data")

    assert storage.load("avatars/abc.webp") == b"data"
    assert not list(tmp_path.rglob("*.tmp"))
    storage.delete("avatars/abc.webp")
    assert storage.load("avatars/abc.webp") is None
    storage.delete("avatars/abc.webp")  # already gone: nothing happens


@pytest.mark.parametrize(
    "key", ["../secret", "/etc/passwd", "a/../b", "C:/x", "a//b", "", "a b", "a\\b"]
)
def test_keys_cannot_leave_the_storage(key: str) -> None:
    with pytest.raises(ValueError, match="Invalid storage key"):
        check_key(key)
