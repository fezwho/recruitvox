"""Writes the report of a finished interview in the background."""

import logging
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.model import ModelFailed
from app.models import REPORT_TIMEOUT, Interview
from app.scoring import score_interview

log = logging.getLogger(__name__)


def claim(db: Session, interview_id: UUID) -> bool:
    """Only one report is written at a time, and only when there is none yet.

    One statement, so that two requests at the same moment can't both succeed.
    """
    now = datetime.now(UTC)
    claimed = db.scalar(
        update(Interview)
        .where(
            Interview.id == interview_id,
            Interview.finished_at.is_not(None),
            Interview.report_written_at.is_(None),
            or_(
                Interview.report_started_at.is_(None),
                Interview.report_started_at < now - REPORT_TIMEOUT,
            ),
        )
        .values(report_started_at=now)
        .returning(Interview.id)
    )
    return claimed is not None


def write(interview_id: UUID) -> None:
    """If the server stops halfway, the claim runs out and a person can start it again."""
    with SessionLocal() as db:
        row = db.execute(
            select(Interview.brief, Interview.transcript).where(Interview.id == interview_id)
        ).one_or_none()
    if not row:
        return
    brief, transcript = row
    # In the order of speaking. When both talk at once, they arrive in the order they ended.
    turns = sorted(transcript, key=lambda turn: datetime.fromisoformat(turn["at"]))
    try:
        # Without a database connection, because this takes a while.
        report = score_interview(brief, turns)
    except Exception as error:
        if not isinstance(error, ModelFailed):
            log.exception("Could not write the report of interview %s", interview_id)
        else:
            log.error("Could not write the report of interview %s: %s", interview_id, error)
        result = {"report_started_at": None}
    else:
        result = {
            "report": report.model_dump(mode="json"),
            "score": report.overall,
            "report_written_at": datetime.now(UTC),
        }
    with SessionLocal() as db:
        # Changes nothing if the interview was deleted in the meantime.
        db.execute(update(Interview).where(Interview.id == interview_id).values(**result))
        db.commit()
