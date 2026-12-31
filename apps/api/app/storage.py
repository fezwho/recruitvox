"""Keeps uploaded files. A private folder for now; Backblaze B2 replaces it when we go online."""

from pathlib import Path

from app.config import settings


def save(key: str, data: bytes) -> None:
    path = _path(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def read(key: str) -> bytes:
    return _path(key).read_bytes()


def delete(key: str) -> None:
    _path(key).unlink(missing_ok=True)


def _path(key: str) -> Path:
    # Keys are always made by our code. Nothing a visitor types may end up in one.
    return settings.storage_dir / key
