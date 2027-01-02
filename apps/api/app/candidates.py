import uuid
from datetime import datetime
from typing import Annotated
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Form, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import limits, storage
from app.cv import MAX_BYTES, UnreadableCv, read_cv
from app.jobs import get_job
from app.models import Candidate, Interview, InterviewState, ReportState, User
from app.plan import Part, Plan
from app.schemas import Email, Name, Output, Question
from app.security import CurrentUser, Db, EditorUser

router = APIRouter(prefix="/api")

MEDIA_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


class InterviewSummary(Output):
    state: InterviewState
    expires_at: datetime
    finished_at: datetime | None
    report_state: ReportState | None  # None before the interview is finished
    score: float | None  # out of 5. None without a report, or without evidence for any score


class CandidateSummary(Output):
    id: UUID
    name: str
    email: str
    approved: bool  # this candidate's own questions
    ready: bool  # everything is approved, so an interview link may be made
    interview: InterviewSummary | None
    created_at: datetime


class JobTitle(Output):
    id: UUID
    title: str
    interview_minutes: int
    approved: bool
    parts: list[Part]


class CandidateOut(CandidateSummary):
    job: JobTitle
    plan: Plan
    cv_text: str
    questions: list[Question]


@router.get("/jobs/{job_id}/candidates")
def list_candidates(job_id: UUID, user: CurrentUser, db: Db) -> list[CandidateSummary]:
    job = get_job(db, user, job_id)
    candidates = db.scalars(
        select(Candidate)
        .outerjoin(Interview)
        .where(Candidate.job_id == job.id)
        .order_by(Interview.score.desc().nulls_last(), Candidate.created_at.desc())
    )
    return [CandidateSummary.model_validate(candidate) for candidate in candidates]


@router.post("/jobs/{job_id}/candidates", status_code=201)
def add_candidate(
    job_id: UUID,
    name: Annotated[Name, Form()],
    email: Annotated[Email, Form()],
    cv: UploadFile,
    user: EditorUser,
    db: Db,
) -> CandidateOut:
    limits.use(db, limits.CVS, user.company_id)
    job = get_job(db, user, job_id)
    data = cv.file.read(MAX_BYTES + 1)
    try:
        kind, text = read_cv(data)
    except UnreadableCv as exc:
        raise HTTPException(422, str(exc)) from exc

    candidate_id = uuid.uuid4()
    candidate = Candidate(
        id=candidate_id,
        company_id=user.company_id,
        job_id=job.id,
        name=name,
        email=email,
        cv_key=f"{user.company_id}/{candidate_id}.{kind}",
        cv_text=text,
    )
    db.add(candidate)
    try:
        db.flush()
    except IntegrityError as exc:
        raise HTTPException(409, "This job already has a candidate with that email") from exc
    storage.save(candidate.cv_key, data)
    db.commit()
    return CandidateOut.model_validate(candidate)


@router.get("/candidates/{candidate_id}")
def read_candidate(candidate_id: UUID, user: CurrentUser, db: Db) -> CandidateOut:
    return CandidateOut.model_validate(get_candidate(db, user, candidate_id))


@router.get("/candidates/{candidate_id}/cv")
def download_cv(candidate_id: UUID, user: CurrentUser, db: Db) -> Response:
    candidate = get_candidate(db, user, candidate_id)
    kind = candidate.cv_key.rpartition(".")[2]
    return Response(
        storage.read(candidate.cv_key),
        media_type=MEDIA_TYPES[kind],
        headers={
            # Always saved as a file and never opened as a page of our site, because a stranger
            # made it.
            "Content-Disposition": "attachment; filename*=UTF-8''"
            + quote(f"{candidate.name} CV.{kind}", safe=""),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.delete("/candidates/{candidate_id}", status_code=204)
def delete_candidate(candidate_id: UUID, user: EditorUser, db: Db) -> None:
    candidate = get_candidate(db, user, candidate_id)
    files = storage.files_of(db, Candidate.id == candidate.id)
    db.delete(candidate)
    db.commit()
    storage.delete(*files)


def get_candidate(db: Db, user: User, candidate_id: UUID, *, lock: bool = False) -> Candidate:
    """The only way to load one candidate. Another company's looks like it doesn't exist."""
    query = select(Candidate).where(
        Candidate.id == candidate_id, Candidate.company_id == user.company_id
    )
    candidate = db.scalar(query.with_for_update() if lock else query)
    if not candidate:
        raise HTTPException(404, "Candidate not found")
    return candidate
