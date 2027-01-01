"""What a candidate can do with their private link. There is no account and no login."""

import json
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Body, Depends, HTTPException
from livekit import api
from pydantic import Field
from sqlalchemy import func, select

from app import rooms, storage
from app.config import settings
from app.models import Interview, InterviewState, Moment, MomentKind, Recording
from app.plan import PartKind
from app.schemas import Input, Output
from app.security import Bearer, Db, hash_token

router = APIRouter(prefix="/api/interview")

# Must match AGENT_NAME in apps/agent/src/agent.py.
AGENT_NAME = "recruitvox-interviewer"

# Joining again after a lost connection is fine. Endless restarts would spend our credits.
MAX_STARTS = 10
# An interviewer that hasn't arrived by now isn't coming.
ARRIVAL_TIME = timedelta(seconds=20)
# LiveKit closes a room when only the interviewer is left. This gives a candidate who lost the
# connection time to come back. A little longer than ABSENCE_SECONDS in apps/agent/src/absence.py.
SECONDS_TO_COME_BACK = 210
MAX_PIECE_BYTES = 10 * 1024 * 1024
MAX_RECORDING_BYTES = 1024 * 1024 * 1024
MAX_MOMENTS = 200


class VisiblePart(Output):
    title: str
    minutes: int


class Invitation(Output):
    company: str
    role: str
    candidate: str
    minutes: int
    parts: list[VisiblePart]
    about: str  # what the company wrote for candidates, such as the pay range
    state: InterviewState
    broke_off: bool  # ended by a failure on our side


class Start(Input):
    # Joining is impossible without agreeing to be recorded.
    consent: Literal[True]


class JoinDetails(Output):
    server_url: str
    participant_token: str


class NewRecording(Input):
    media_type: Literal["video/webm", "video/mp4"]


class RecordingId(Output):
    id: UUID


class Saved(Output):
    size: int


class NewMoment(Input):
    id: UUID
    kind: MomentKind
    # How long ago it began. The candidate's clock can be wrong, but not the time since.
    seconds_ago: Annotated[float, Field(ge=0, le=7200)]
    seconds: Annotated[int, Field(ge=1, le=7200)]


def linked_interview(token: Bearer, db: Db) -> Interview:
    # Locked, so that two tabs can't start or finish the same interview at the same moment.
    interview = db.scalar(
        select(Interview).where(Interview.token_hash == hash_token(token)).with_for_update()
    )
    if not interview or interview.state == InterviewState.expired:
        raise HTTPException(
            404, "This interview link has expired or was replaced. Ask the company for a new one."
        )
    return interview


LinkedInterview = Annotated[Interview, Depends(linked_interview)]


@router.get("")
def open_link(interview: LinkedInterview) -> Invitation:
    # Only what the candidate may know. The questions and notes in the brief stay here.
    brief = interview.brief
    return Invitation(
        company=brief["company"],
        role=brief["role"],
        candidate=brief["candidate"],
        minutes=interview.minutes,
        parts=[
            VisiblePart(
                title="Your questions" if part["kind"] == PartKind.closing else part["title"],
                minutes=max(1, round(part["seconds"] / 60)),
            )
            for part in brief.get("parts", [])
        ],
        about=brief.get("tell_candidates", ""),
        state=interview.state,
        broke_off=interview.broke_off,
    )


@router.post("/start", status_code=201)
def start(body: Start, interview: LinkedInterview, db: Db) -> JoinDetails:
    """Give out a short-lived pass to join this interview's own room."""
    if not (settings.livekit_url and settings.livekit_api_key and settings.livekit_api_secret):
        raise HTTPException(503, "LiveKit is not configured")
    if not settings.interviewer_key:
        raise HTTPException(503, "INTERVIEWER_KEY is not set")
    if interview.state == InterviewState.finished:
        raise HTTPException(409, "This interview is already finished")
    if interview.starts >= MAX_STARTS:
        raise HTTPException(409, "This link was used too many times. Ask the company for a new one")

    now = datetime.now(UTC)
    joining_again = interview.state == InterviewState.live
    if joining_again and now - interview.started_at > ARRIVAL_TIME:
        joining_again = not rooms.close_if_abandoned(_room(interview))
    interview.starts += 1
    interview.consented_at = interview.consented_at or now
    if not joining_again:
        interview.started_at = now
    db.commit()

    token = (
        api.AccessToken(settings.livekit_api_key, settings.livekit_api_secret)
        # The same name and room until the call ends, so that joining again continues it.
        .with_identity(f"candidate-{interview.id}")
        .with_ttl(timedelta(minutes=10))  # time allowed to join, not the interview length
        .with_grants(
            api.VideoGrants(
                room_join=True,
                room=_room(interview),
                can_publish_sources=["camera", "microphone"],
            )
        )
        .with_room_config(
            api.RoomConfiguration(
                departure_timeout=SECONDS_TO_COME_BACK,
                agents=[
                    api.RoomAgentDispatch(
                        agent_name=AGENT_NAME,
                        # The candidate can read this inside the token. The interviewer uses the
                        # ID to fetch the real brief from interviewer.py.
                        metadata=json.dumps({"interview_id": str(interview.id)}),
                        deployment=settings.agent_deployment,
                    )
                ],
            )
        )
    )
    return JoinDetails(server_url=settings.livekit_url, participant_token=token.to_jwt())


@router.post("/recordings", status_code=201)
def start_recording(body: NewRecording, interview: LinkedInterview, db: Db) -> RecordingId:
    _still_recording(interview)
    count = db.scalar(
        select(func.count()).select_from(Recording).where(Recording.interview_id == interview.id)
    )
    if count >= MAX_STARTS:
        raise HTTPException(409, "There are too many recordings of this interview")
    recording_id = uuid4()
    kind = body.media_type.partition("/")[2]
    db.add(
        Recording(
            id=recording_id,
            interview_id=interview.id,
            key=f"{interview.company_id}/{recording_id}.{kind}",
            media_type=body.media_type,
        )
    )
    db.commit()
    return RecordingId(id=recording_id)


@router.post("/recordings/{recording_id}")
def save_piece(
    recording_id: UUID,
    offset: int,
    piece: Annotated[bytes, Body(media_type="application/octet-stream")],
    interview: LinkedInterview,
    db: Db,
) -> Saved:
    """Adds the next few seconds of video, so that a crash loses very little."""
    _still_recording(interview)
    recording = db.scalar(
        select(Recording).where(
            Recording.id == recording_id, Recording.interview_id == interview.id
        )
    )
    if not recording:
        raise HTTPException(404, "Recording not found")
    end = offset + len(piece)
    if len(piece) > MAX_PIECE_BYTES or end > MAX_RECORDING_BYTES:
        raise HTTPException(413, "The recording is too large")
    if offset == recording.size:
        storage.write_at(recording.key, offset, piece)
        recording.size = end
        db.commit()
    elif not 0 <= offset <= end <= recording.size:  # not a repeat of a piece we already have
        raise HTTPException(409, "A piece of the recording is missing")
    return Saved(size=recording.size)


@router.post("/watched", status_code=204)
def watched(interview: LinkedInterview, db: Db) -> None:
    """The browser can check the camera picture, so an empty list means nothing stood out."""
    _still_recording(interview)
    interview.watched = True
    db.commit()


@router.post("/moments", status_code=204)
def save_moment(body: NewMoment, interview: LinkedInterview, db: Db) -> None:
    _still_recording(interview)
    if db.get(Moment, body.id):
        return  # sent again, because our first answer got lost
    if len(interview.moments) >= MAX_MOMENTS:
        raise HTTPException(409, "There are too many moments for this interview")
    db.add(
        Moment(
            id=body.id,
            interview_id=interview.id,
            kind=body.kind,
            at=datetime.now(UTC) - timedelta(seconds=body.seconds_ago),
            seconds=body.seconds,
        )
    )
    db.commit()


def _room(interview: Interview) -> str:
    """Every call gets a new name. LiveKit reopens a closed room without its interviewer."""
    return f"interview-{interview.id}-{interview.started_at.timestamp() * 1000:.0f}"


def _still_recording(interview: Interview) -> None:
    """The last pieces arrive after the call. Later than that, nothing may be added."""
    ended = interview.finished_at
    if not interview.started_at or (ended and datetime.now(UTC) > ended + timedelta(hours=1)):
        raise HTTPException(409, "This interview is not being recorded")
