from datetime import datetime
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import Field, StringConstraints
from sqlalchemy import select

from app import storage
from app.models import Candidate, Job, Level, User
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


class JobInput(Input):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10_000)
    ]
    level: Level
    interview_minutes: Annotated[int, Field(ge=4, le=60)]
    looking_for: Annotated[list[LookingFor], Field(min_length=1, max_length=10)]


class JobSummary(Output):
    id: UUID
    title: str
    level: Level
    interview_minutes: int
    created_at: datetime


class JobOut(JobSummary):
    description: str
    looking_for: list[LookingFor]
    questions: list[Question]
    approved: bool


@router.get("")
def list_jobs(user: CurrentUser, db: Db) -> list[JobSummary]:
    jobs = db.scalars(
        select(Job).where(Job.company_id == user.company_id).order_by(Job.created_at.desc())
    )
    return [JobSummary.model_validate(job) for job in jobs]


@router.post("", status_code=201)
def create_job(body: JobInput, user: EditorUser, db: Db) -> JobOut:
    job = Job(company_id=user.company_id, **body.model_dump(mode="json"))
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
    if db.is_modified(job):
        # The questions were approved for the job as it was, so a person has to look again.
        job.questions_approved_at = None
    db.commit()
    return JobOut.model_validate(job)


@router.delete("/{job_id}", status_code=204)
def delete_job(job_id: UUID, user: EditorUser, db: Db) -> None:
    job = get_job(db, user, job_id)
    cv_keys = db.scalars(select(Candidate.cv_key).where(Candidate.job_id == job.id)).all()
    db.delete(job)
    db.commit()
    for cv_key in cv_keys:
        storage.delete(cv_key)


def get_job(db: Db, user: User, job_id: UUID) -> Job:
    """The only way to load one job. Another company's job looks like it doesn't exist."""
    job = db.scalar(select(Job).where(Job.id == job_id, Job.company_id == user.company_id))
    if not job:
        raise HTTPException(404, "Job not found")
    return job
