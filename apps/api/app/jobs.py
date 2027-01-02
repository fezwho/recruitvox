from datetime import datetime
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import AfterValidator, Field, StringConstraints
from sqlalchemy import func, select

from app import storage
from app.models import Candidate, Interview, Job, Level, User
from app.plan import MAX_MINUTES, MIN_MINUTES, Part, Practical, default_parts, refit
from app.schemas import Input, Output, Question
from app.security import CurrentUser, Db, EditorUser

router = APIRouter(prefix="/api/jobs")


class Importance(StrEnum):
    must = "must"
    important = "important"
    nice = "nice"


class LookingFor(Input):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    importance: Importance


def _each_once[Item](items: list[Item]) -> list[Item]:
    return list(dict.fromkeys(items))


LongText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=3000)]


class JobInput(Input):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10_000)
    ]
    level: Level
    interview_minutes: Annotated[int, Field(ge=MIN_MINUTES, le=MAX_MINUTES)]
    looking_for: Annotated[list[LookingFor], Field(min_length=1, max_length=10)]
    practical: Annotated[list[Practical], AfterValidator(_each_once), Field(default_factory=list)]
    practical_own: Annotated[
        list[
            Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
        ],
        Field(max_length=3, default_factory=list),
    ]
    team_values: LongText = ""
    tell_candidates: LongText = ""


class JobSummary(Output):
    id: UUID
    title: str
    level: Level
    interview_minutes: int
    created_at: datetime


class JobRow(JobSummary):
    """One line of the list of jobs, with what tells you whether it needs you."""

    approved: bool
    candidates: int
    interviewed: int


class JobOut(JobSummary):
    description: str
    looking_for: list[LookingFor]
    practical: list[Practical]
    practical_own: list[str]
    team_values: str
    tell_candidates: str
    parts: list[Part]
    questions: list[Question]
    approved: bool


@router.get("")
def list_jobs(user: CurrentUser, db: Db) -> list[JobRow]:
    rows = db.execute(
        select(Job, func.count(Candidate.id), func.count(Interview.finished_at))
        .outerjoin(Candidate, Candidate.job_id == Job.id)
        .outerjoin(Interview, Interview.candidate_id == Candidate.id)
        .where(Job.company_id == user.company_id)
        .group_by(Job.id)
        .order_by(Job.created_at.desc())
    )
    return [
        JobRow(
            **JobSummary.model_validate(job).model_dump(),
            approved=job.approved,
            candidates=candidates,
            interviewed=interviewed,
        )
        for job, candidates, interviewed in rows
    ]


@router.post("", status_code=201)
def create_job(body: JobInput, user: EditorUser, db: Db) -> JobOut:
    parts = default_parts(body.interview_minutes, len(body.practical + body.practical_own))
    job = Job(company_id=user.company_id, **body.model_dump(mode="json"), parts=_plain(parts))
    db.add(job)
    db.commit()
    return JobOut.model_validate(job)


@router.get("/{job_id}")
def read_job(job_id: UUID, user: CurrentUser, db: Db) -> JobOut:
    return JobOut.model_validate(get_job(db, user, job_id))


@router.put("/{job_id}")
def update_job(job_id: UUID, body: JobInput, user: EditorUser, db: Db) -> JobOut:
    job = get_job(db, user, job_id)
    for field, value in body.model_dump(mode="json").items():
        setattr(job, field, value)
    parts = [Part.model_validate(part) for part in job.parts]
    practical = len(job.practical) + len(job.practical_own)
    job.parts = _plain(refit(parts, job.interview_minutes, practical))
    if db.is_modified(job):
        # The questions were approved for the job as it was, so a person has to look again.
        job.questions_approved_at = None
    db.commit()
    return JobOut.model_validate(job)


@router.delete("/{job_id}", status_code=204)
def delete_job(job_id: UUID, user: EditorUser, db: Db) -> None:
    job = get_job(db, user, job_id)
    files = storage.files_of(db, Candidate.job_id == job.id)
    db.delete(job)
    db.commit()
    storage.delete(*files)


def _plain(parts: list[Part]) -> list[dict]:
    return [part.model_dump(mode="json") for part in parts]


def get_job(db: Db, user: User, job_id: UUID) -> Job:
    """The only way to load one job. Another company's job looks like it doesn't exist."""
    job = db.scalar(select(Job).where(Job.id == job_id, Job.company_id == user.company_id))
    if not job:
        raise HTTPException(404, "Job not found")
    return job
