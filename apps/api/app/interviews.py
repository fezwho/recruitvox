"""What a company does with an interview: make the link, then watch and read the result."""

from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse
from pydantic import Field
from sqlalchemy import select

from app import mail, reports, storage
from app.candidates import InterviewSummary, get_candidate
from app.models import Candidate, Interview, InterviewState, MomentKind, Recording, User
from app.schemas import Input, Output
from app.scoring import Report
from app.security import CurrentUser, Db, EditorUser, new_token

router = APIRouter(prefix="/api/candidates/{candidate_id}/interview")


class NewLink(Input):
    days: Annotated[int, Field(ge=1, le=30)]


class CreatedLink(InterviewSummary):
    token: str  # shown once, because only its hash is stored
    emailed: mail.Delivery


class Turn(Output):
    speaker: Literal["interviewer", "candidate"]
    text: str
    at: datetime


class RecordingOut(Output):
    id: UUID
    started_at: datetime


class MomentOut(Output):
    kind: MomentKind
    at: datetime
    seconds: int


class InterviewOut(InterviewSummary):
    transcript: list[Turn] | None
    recordings: list[RecordingOut]
    watched: bool
    moments: list[MomentOut]
    report: Report | None


@router.post("", status_code=201)
def create_link(candidate_id: UUID, body: NewLink, user: EditorUser, db: Db) -> CreatedLink:
    # Locked, so that nobody can change the questions between this check and the copy.
    candidate = get_candidate(db, user, candidate_id, lock=True)
    db.refresh(candidate.job, with_for_update=True)
    if not candidate.ready:
        raise HTTPException(409, "Approve the questions before you create a link")
    files: list[str] = []
    if old := candidate.interview:
        if old.state == InterviewState.live:
            raise HTTPException(409, "The interview is happening right now")
        if old.state == InterviewState.finished:
            raise HTTPException(409, "Delete the finished interview before you create a new link")
        # A new link replaces the old one. Leftovers of an interrupted interview go too.
        files = [recording.key for recording in old.recordings]
        db.delete(old)
        db.flush()
    token, token_hash = new_token()
    interview = Interview(
        company_id=user.company_id,
        candidate_id=candidate.id,
        token_hash=token_hash,
        expires_at=datetime.now(UTC) + timedelta(days=body.days),
        minutes=candidate.job.interview_minutes,
        brief=_brief(candidate, user),
    )
    db.add(interview)
    send = partial(
        mail.send_interview_link,
        to=candidate.email,
        name=candidate.name,
        company=user.company.name,
        role=candidate.job.title,
        minutes=candidate.plan.minutes,
        until=interview.expires_at,
        token=token,
        reply_to=user.email,
    )
    db.commit()
    storage.delete(*files)
    emailed = send()  # after saving, so that nobody gets a link that doesn't exist
    summary = InterviewSummary.model_validate(interview).model_dump()
    return CreatedLink(**summary, token=token, emailed=emailed)


@router.get("")
def read_interview(candidate_id: UUID, user: CurrentUser, db: Db) -> InterviewOut:
    return InterviewOut.model_validate(_get_interview(db, user, candidate_id))


@router.delete("", status_code=204)
def delete_interview(candidate_id: UUID, user: EditorUser, db: Db) -> None:
    interview = _get_interview(db, user, candidate_id)
    if interview.state == InterviewState.live:
        raise HTTPException(409, "The interview is happening right now")
    files = [recording.key for recording in interview.recordings]
    db.delete(interview)
    db.commit()
    storage.delete(*files)


@router.post("/report", status_code=204)
def write_report(candidate_id: UUID, user: EditorUser, db: Db, background: BackgroundTasks) -> None:
    """Only for a report that failed. An existing one stays as it is."""
    interview = _get_interview(db, user, candidate_id)
    if not reports.claim(db, interview.id):
        raise HTTPException(409, "There is a report already, or it is being written")
    background.add_task(reports.write, interview.id)
    db.commit()


@router.get("/recordings/{recording_id}")
def watch(candidate_id: UUID, recording_id: UUID, user: CurrentUser, db: Db) -> FileResponse:
    interview = _get_interview(db, user, candidate_id)
    recording = db.scalar(
        select(Recording).where(
            Recording.id == recording_id, Recording.interview_id == interview.id
        )
    )
    if not recording or not recording.size:
        raise HTTPException(404, "Recording not found")
    # Answers requests for a part of the file, which is how a video player jumps ahead.
    return FileResponse(
        storage.path(recording.key),
        media_type=recording.media_type,
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
    )


def _get_interview(db: Db, user: User, candidate_id: UUID) -> Interview:
    interview = get_candidate(db, user, candidate_id).interview
    if not interview:
        raise HTTPException(404, "This candidate has no interview yet")
    return interview


def _brief(candidate: Candidate, user: User) -> dict:
    job = candidate.job
    return {
        "company": user.company.name,
        "role": job.title,
        "level": job.level,
        "job_description": job.description,
        "looking_for": job.looking_for,
        "questions": candidate.plan.questions,
        "candidate": candidate.name,
        "cv": candidate.cv_text,
    }
