"""LiveKit rooms, where the calls take place."""

import asyncio
import logging

import aiohttp
from livekit import api
from livekit.protocol.models import ParticipantInfo

from app.config import settings

logger = logging.getLogger(__name__)


def close_if_abandoned(room: str) -> bool:
    """
    Close a room without an interviewer, so that one who is late can't show up there. LiveKit
    only calls one when a room is new, so joining this one again would never help.
    """
    try:
        return asyncio.run(_close_if_abandoned(room))
    except (api.TwirpError, aiohttp.ClientError, TimeoutError) as error:
        if isinstance(error, api.TwirpError) and error.code == api.TwirpErrorCode.NOT_FOUND:
            return True  # already closed
        logger.warning("Could not check room %s: %s", room, error)
        return False


async def _close_if_abandoned(room: str) -> bool:
    async with api.LiveKitAPI(
        settings.livekit_url,
        settings.livekit_api_key,
        settings.livekit_api_secret,
        timeout=aiohttp.ClientTimeout(total=5),
    ) as livekit:
        found = await livekit.room.list_participants(api.ListParticipantsRequest(room=room))
        if any(person.kind == ParticipantInfo.Kind.AGENT for person in found.participants):
            return False
        await livekit.room.delete_room(api.DeleteRoomRequest(room=room))
        return True
