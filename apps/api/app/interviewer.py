"""For our own voice interviewer only: it fetches its brief here and hands in the transcript."""

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import AwareDatetime, Field
from sqlalchemy import select

from app import reports
from app.models import Interview
from app.plan import interview_seconds
from app.schemas import Input, Output
from app.security import Db, interviewer_only

router = APIRouter(
    prefix="/api/interviewer/{interview_id}", dependencies=[Depends(interviewer_only)]
)

IMPORTANCE = {"must": "must have", "important": "important", "nice": "nice to have"}


class Brief(Output):
    company: str
    role: str
    level: str
    job_description: str
    looking_for: list[str]
    questions: list[str]
    candidate: str
    cv: str


class Assignment(Output):
    seconds: int
    brief: Brief


class SpokenTurn(Input):
    speaker: Literal["interviewer", "candidate"]
    text: Annotated[str, Field(max_length=20_000)]
    at: AwareDatetime


class Transcript(Input):
    turns: Annotated[list[SpokenTurn], Field(max_length=2000)]


@router.get("")
def read_brief(interview_id: UUID, db: Db) -> Assignment:
    interview = _get_interview(db, interview_id)
    brief = interview.brief
    return Assignment(
        seconds=interview_seconds(interview.minutes),
        brief=Brief(
            **brief
            | {
                "looking_for": [
                    f"{item['text']} ({IMPORTANCE[item['importance']]})"
                    for item in brief["looking_for"]
                ],
                # Without the notes on good answers, so it can't give them away.
                "questions": [question["text"] for question in brief["questions"]],
            }
        ),
    )


@router.post("/transcript", status_code=204)
def save_transcript(
    interview_id: UUID, body: Transcript, db: Db, background: BackgroundTasks
) -> None:
    interview = _get_interview(db, interview_id)
    if interview.finished_at:
        return
    if any(turn.speaker == "candidate" for turn in body.turns):
        interview.transcript = body.model_dump(mode="json")["turns"]
        interview.finished_at = datetime.now(UTC)
        db.flush()
        reports.claim(db, interview.id)
        background.add_task(reports.write, interview.id)
    else:
        # Nothing was said, for example because the microphone failed. Let them try again.
        interview.started_at = None
    db.commit()


def _get_interview(db: Db, interview_id: UUID) -> Interview:
    interview = db.scalar(select(Interview).where(Interview.id == interview_id).with_for_update())
    if not interview:
        raise HTTPException(404, "Interview not found")
    return interview
