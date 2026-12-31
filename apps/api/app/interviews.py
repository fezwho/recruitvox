import json
import uuid
from datetime import timedelta

from fastapi import APIRouter, HTTPException
from livekit import api
from pydantic import BaseModel

from app.config import settings

router = APIRouter(prefix="/api/interviews")

# Must match AGENT_NAME in apps/agent/src/agent.py.
AGENT_NAME = "scanner-interviewer"


class JoinDetails(BaseModel):
    server_url: str
    participant_token: str


# Development only: anyone who can reach this can start an interview and spend credits.
# It must require an invite link (Phase 4) before the site goes online.
@router.post("", status_code=201)
def create_interview() -> JoinDetails:
    """Create a private room and a short-lived pass for one candidate to join it.

    Takes no input on purpose: the server chooses the room, identity and interviewer.
    """
    if not (settings.livekit_url and settings.livekit_api_key and settings.livekit_api_secret):
        raise HTTPException(status_code=503, detail="LiveKit is not configured")

    interview_id = uuid.uuid4()
    # The candidate can read this metadata inside the token, but can't change it.
    # Never put questions or scoring notes here.
    metadata = json.dumps({"interview_seconds": settings.interview_seconds})
    token = (
        api.AccessToken(settings.livekit_api_key, settings.livekit_api_secret)
        .with_identity(f"candidate-{interview_id}")
        .with_ttl(timedelta(minutes=10))  # time allowed to join, not the interview length
        .with_grants(
            api.VideoGrants(
                room_join=True,
                room=f"interview-{interview_id}",
                can_publish_sources=["camera", "microphone"],
            )
        )
        .with_room_config(
            api.RoomConfiguration(
                agents=[
                    api.RoomAgentDispatch(
                        agent_name=AGENT_NAME,
                        metadata=metadata,
                        deployment=settings.agent_deployment,
                    )
                ]
            )
        )
    )
    return JoinDetails(server_url=settings.livekit_url, participant_token=token.to_jwt())
