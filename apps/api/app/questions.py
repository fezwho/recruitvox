"""The plan of an interview and its questions: AI drafts them, a person edits and approves them."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import Field, StringConstraints, model_validator

from app import limits
from app.candidates import CandidateOut, get_candidate
from app.drafting import DraftQuestion, draft_for_candidate, draft_one_more, draft_plan
from app.jobs import JobOut, get_job
from app.model import ModelFailed, OutOfCredits
from app.models import Candidate, Job, User
from app.plan import (
    MAX_MINUTES,
    MAX_TOPICS,
    MIN_MINUTES,
    TITLES,
    PartKind,
    default_parts,
    parts_to_draft,
)
from app.schemas import MAX_GOOD_ANSWER, MAX_QUESTION, Input, Question
from app.security import Db, EditorUser

router = APIRouter(prefix="/api")

MAX_TITLE = 60
PartId = Annotated[str, StringConstraints(pattern=r"^[\w-]{1,40}$")]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TITLE)]


class QuestionInput(Input):
    part: PartId
    text: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_QUESTION)
    ]
    good_answer: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=MAX_GOOD_ANSWER)
    ]


class QuestionsInput(Input):
    """Approving sends the questions along, so what gets approved is what the person saw."""

    questions: Annotated[list[QuestionInput], Field(max_length=30)]
    approved: bool

    @model_validator(mode="after")
    def something_to_approve(self):
        if self.approved and not self.questions:
            raise ValueError("There are no questions to approve")
        return self


class PartInput(Input):
    id: PartId
    kind: PartKind
    title: Title
    minutes: Annotated[int, Field(ge=1, le=MAX_MINUTES)]


class PlanInput(QuestionsInput):
    """The questions together with the parts they belong to."""

    parts: Annotated[list[PartInput], Field(max_length=MAX_TOPICS + 3)]

    @model_validator(mode="after")
    def a_sensible_order(self):
        kinds = [part.kind for part in self.parts]
        middle = kinds[1:-1]
        if middle and middle[-1] == PartKind.practical:
            middle.pop()
        if (
            kinds[:1] != [PartKind.opening]
            or kinds[-1:] != [PartKind.closing]
            or set(middle) != {PartKind.topic}
            or len(middle) > MAX_TOPICS
        ):
            raise ValueError("The parts are not in a possible order")
        ids = {part.id for part in self.parts if part.kind in (PartKind.opening, PartKind.topic)}
        if len({part.id for part in self.parts}) < len(self.parts):
            raise ValueError("Two parts have the same ID")
        titles = [
            part.title.casefold() if part.kind == PartKind.topic else TITLES[part.kind].casefold()
            for part in self.parts
        ]
        if len(set(titles)) < len(titles):  # the report tells them apart by name
            raise ValueError("Two parts have the same name")
        if any(question.part not in ids for question in self.questions):
            raise ValueError("A question belongs to no part")
        return self


class WrittenInput(Input):
    """What is on the person's screen, which may not be saved yet."""

    kind: Literal["opening", "topic"]
    title: Title
    written: Annotated[
        list[Annotated[str, StringConstraints(max_length=MAX_QUESTION)]], Field(max_length=30)
    ]


@router.put("/jobs/{job_id}/plan")
def save_job_plan(job_id: UUID, body: PlanInput, user: EditorUser, db: Db) -> JobOut:
    job = get_job(db, user, job_id)
    minutes = sum(part.minutes for part in body.parts)
    if not MIN_MINUTES <= minutes <= MAX_MINUTES:
        raise HTTPException(
            422, f"An interview lasts {MIN_MINUTES} to {MAX_MINUTES} minutes, not {minutes}."
        )
    has_practical = any(part.kind == PartKind.practical for part in body.parts)
    if has_practical != bool(job.practical or job.practical_own):
        raise HTTPException(
            409, "Someone changed the practical questions of this job. Reload the page."
        )
    job.parts = [
        part.model_dump(mode="json")
        # Only topics have a name of their own.
        | ({} if part.kind == PartKind.topic else {"title": TITLES[part.kind]})
        for part in body.parts
    ]
    job.interview_minutes = minutes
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


@router.post("/jobs/{job_id}/plan/draft")
def draft_job_plan(job_id: UUID, user: EditorUser, db: Db) -> JobOut:
    job = get_job(db, user, job_id)
    before = (job.questions, job.parts, job.interview_minutes)
    practical = len(job.practical) + len(job.practical_own)
    minutes = job.interview_minutes
    _count_and_let_go(db, user)
    drafted = _ask(lambda: draft_plan(job, parts_to_draft(minutes, practical)))
    job = get_job(db, user, job_id)
    if (job.questions, job.parts, job.interview_minutes) != before:
        raise HTTPException(409, "Someone changed this plan while the AI was writing.")
    titles = [topic.title[:MAX_TITLE] for topic in drafted.topics]
    parts = default_parts(minutes, practical, titles)
    sets = [drafted.opening, *(topic.questions for topic in drafted.topics)]
    job.parts = [part.model_dump(mode="json") for part in parts]
    job.questions = [
        _fit(part.id, question)
        for part, questions in zip(parts, sets, strict=False)
        for question in questions
    ]
    job.questions_approved_at = None
    db.commit()
    return JobOut.model_validate(job)


@router.post("/candidates/{candidate_id}/questions/draft")
def draft_candidate_questions(candidate_id: UUID, user: EditorUser, db: Db) -> CandidateOut:
    candidate = get_candidate(db, user, candidate_id)
    job, before = candidate.job, candidate.questions
    _count_and_let_go(db, user)
    drafted = _ask(lambda: draft_for_candidate(job, candidate.cv_text))
    candidate = get_candidate(db, user, candidate_id)
    if candidate.questions != before:
        raise HTTPException(409, "Someone changed these questions while the AI was writing.")
    candidate.questions = [_fit(part.id, question) for part, question in drafted]
    candidate.questions_approved_at = None
    db.commit()
    return CandidateOut.model_validate(candidate)


@router.post("/jobs/{job_id}/plan/draft-one")
def draft_job_question(job_id: UUID, body: WrittenInput, user: EditorUser, db: Db) -> Question:
    """One more question for the person to use or not. Nothing is saved."""
    return _one_more(get_job(db, user, job_id), body, user, db)


@router.post("/candidates/{candidate_id}/questions/draft-one")
def draft_candidate_question(
    candidate_id: UUID, body: WrittenInput, user: EditorUser, db: Db
) -> Question:
    candidate = get_candidate(db, user, candidate_id)
    return _one_more(candidate.job, body, user, db, candidate.cv_text)


def _one_more(job: Job, body: WrittenInput, user: User, db: Db, cv: str | None = None) -> Question:
    _count_and_let_go(db, user)
    opening = body.kind == "opening"
    question = _ask(lambda: draft_one_more(job, opening, body.title, body.written, cv))
    return Question.model_validate(_fit("", question))


def _save(target: Job | Candidate, body: QuestionsInput) -> None:
    target.questions = [question.model_dump() for question in body.questions]
    target.questions_approved_at = datetime.now(UTC) if body.approved else None


def _count_and_let_go(db: Db, user: User) -> None:
    """The model takes seconds. Give the database connection back, so others can use it."""
    limits.use(db, limits.DRAFTS, user.company_id)
    db.expunge_all()
    db.commit()


def _ask[Draft](draft: Callable[[], Draft]) -> Draft:
    try:
        return draft()
    except OutOfCredits as exc:
        raise HTTPException(
            503, "The AI credits for this month are used up. You can write the questions yourself."
        ) from exc
    except ModelFailed as exc:
        raise HTTPException(
            503, "The AI didn't answer. Please try again, or write the questions yourself."
        ) from exc


def _fit(part: str, question: DraftQuestion) -> dict[str, str]:
    return {
        "part": part,
        "text": question.text.strip()[:MAX_QUESTION],
        "good_answer": question.good_answer[:MAX_GOOD_ANSWER],
    }
