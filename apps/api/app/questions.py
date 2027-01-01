"""Interview questions: AI drafts them, a person edits and approves them."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import Field, StringConstraints, model_validator

from app.candidates import CandidateOut, get_candidate
from app.drafting import DraftQuestion, draft_questions
from app.jobs import JobOut, get_job
from app.model import ModelFailed
from app.models import Candidate, Job
from app.schemas import MAX_GOOD_ANSWER, MAX_QUESTION, Input, Question
from app.security import Db, EditorUser

router = APIRouter(prefix="/api")


class QuestionInput(Input):
    text: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_QUESTION)
    ]
    good_answer: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=MAX_GOOD_ANSWER)
    ]


class QuestionsInput(Input):
    """Approving sends the questions along, so what gets approved is what the person saw."""

    questions: Annotated[list[QuestionInput], Field(max_length=15)]
    approved: bool

    @model_validator(mode="after")
    def something_to_approve(self):
        if self.approved and not self.questions:
            raise ValueError("There are no questions to approve")
        return self


class WrittenInput(Input):
    """The questions on the person's screen, which may not be saved yet."""

    written: Annotated[
        list[Annotated[str, StringConstraints(max_length=MAX_QUESTION)]], Field(max_length=15)
    ]


@router.put("/jobs/{job_id}/questions")
def save_job_questions(job_id: UUID, body: QuestionsInput, user: EditorUser, db: Db) -> JobOut:
    job = get_job(db, user, job_id)
    _save(job, body)
    db.commit()
    return JobOut.model_validate(job)


@router.put("/candidates/{candidate_id}/questions")
def save_candidate_questions(
    candidate_id: UUID, body: QuestionsInput, user: EditorUser, db: Db
) -> CandidateOut:
    candidate = get_candidate(db, user, candidate_id)
    _save(candidate, body)
    db.commit()
    return CandidateOut.model_validate(candidate)


@router.post("/jobs/{job_id}/questions/draft")
def draft_job_questions(job_id: UUID, user: EditorUser, db: Db) -> JobOut:
    job = get_job(db, user, job_id)
    before = job.questions
    _let_go(db)
    drafted = _draft(job)
    job = get_job(db, user, job_id)
    _replace(job, before, drafted)
    db.commit()
    return JobOut.model_validate(job)


@router.post("/candidates/{candidate_id}/questions/draft")
def draft_candidate_questions(candidate_id: UUID, user: EditorUser, db: Db) -> CandidateOut:
    candidate = get_candidate(db, user, candidate_id)
    job, before = candidate.job, candidate.questions
    _let_go(db)
    drafted = _draft(job, candidate.cv_text)
    candidate = get_candidate(db, user, candidate_id)
    _replace(candidate, before, drafted)
    db.commit()
    return CandidateOut.model_validate(candidate)


@router.post("/jobs/{job_id}/questions/draft-one")
def draft_job_question(job_id: UUID, body: WrittenInput, user: EditorUser, db: Db) -> Question:
    """One more question for the person to use or not. Nothing is saved."""
    job = get_job(db, user, job_id)
    _let_go(db)
    return _fit(_draft(job, written=body.written))[0]


@router.post("/candidates/{candidate_id}/questions/draft-one")
def draft_candidate_question(
    candidate_id: UUID, body: WrittenInput, user: EditorUser, db: Db
) -> Question:
    candidate = get_candidate(db, user, candidate_id)
    job = candidate.job
    _let_go(db)
    return _fit(_draft(job, candidate.cv_text, body.written))[0]


def _save(target: Job | Candidate, body: QuestionsInput) -> None:
    target.questions = [question.model_dump() for question in body.questions]
    target.questions_approved_at = datetime.now(UTC) if body.approved else None


def _let_go(db: Db) -> None:
    """The model takes seconds. Give the database connection back, so others can use it."""
    db.expunge_all()
    db.rollback()


def _draft(
    job: Job, cv: str | None = None, written: list[str] | None = None
) -> list[DraftQuestion]:
    try:
        return draft_questions(job, cv, written)
    except ModelFailed as exc:
        raise HTTPException(
            503, "The AI didn't answer. Please try again, or write the questions yourself."
        ) from exc


def _replace(
    target: Job | Candidate, before: list[dict[str, str]], drafted: list[DraftQuestion]
) -> None:
    if target.questions != before:
        raise HTTPException(409, "Someone changed these questions while the AI was writing.")
    target.questions = [question.model_dump() for question in _fit(drafted)]
    target.questions_approved_at = None


def _fit(drafted: list[DraftQuestion]) -> list[Question]:
    return [
        Question(text=q.text.strip()[:MAX_QUESTION], good_answer=q.good_answer[:MAX_GOOD_ANSWER])
        for q in drafted
    ]
