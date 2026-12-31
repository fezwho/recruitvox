"""Keeps uploaded files. A private folder for now; Backblaze B2 replaces it when we go online."""

from pathlib import Path

from sqlalchemy import ColumnElement, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Candidate, Interview, Recording


def save(key: str, data: bytes) -> None:
    file_path = path(key)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_bytes(data)


def write_at(key: str, offset: int, data: bytes) -> None:
    """Adds a piece to a file. Sending the same piece again is harmless."""
    file_path = path(key)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.touch()
    with file_path.open("r+b") as file:
        file.seek(offset)
        file.write(data)


def read(key: str) -> bytes:
    return path(key).read_bytes()


def delete(*keys: str) -> None:
    for key in keys:
        path(key).unlink(missing_ok=True)


def files_of(db: Session, candidates: ColumnElement[bool]) -> list[str]:
    """Every file of these candidates. Ask before deleting their rows, then delete the files."""
    cvs = select(Candidate.cv_key).where(candidates)
    recordings = select(Recording.key).join(Interview).join(Candidate).where(candidates)
    return [*db.scalars(cvs), *db.scalars(recordings)]


def path(key: str) -> Path:
    # Keys are always made by our code. Nothing a visitor types may end up in one.
    return settings.storage_dir / key
