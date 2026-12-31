import asyncio
import json
import logging

from livekit.agents import Agent, AgentSession

logger = logging.getLogger(__name__)

DEFAULT_SECONDS = 240
WRAP_UP_SECONDS = 45

WRAP_UP_NOTE = """
The interview is almost over. Don't start a new topic.
Let the candidate finish, react briefly, and ask if they have one last thing to add.
"""
GOODBYE = "We've reached the end of our time. Thank you for talking with me today. Goodbye!"


def interview_seconds(metadata: str) -> int:
    """Read the time limit our API set. Local tools start the agent without one."""
    return json.loads(metadata)["interview_seconds"] if metadata else DEFAULT_SECONDS


async def run_clock(session: AgentSession, agent: Agent, seconds: float) -> None:
    """End the interview on time, whatever the LLM or the candidate is doing."""
    await asyncio.sleep(max(seconds - WRAP_UP_SECONDS, 0))
    await agent.update_instructions(agent.instructions + WRAP_UP_NOTE)
    await asyncio.sleep(min(seconds, WRAP_UP_SECONDS))

    # Stop listening first, so a late answer can't trigger another reply after the goodbye.
    session.input.set_audio_enabled(False)
    try:
        await session.interrupt(force=True)
        await session.say(GOODBYE, allow_interruptions=False)
    except Exception:
        # A failed goodbye must not leave the call running and using credits.
        logger.exception("Could not say goodbye")
    session.shutdown(drain=False)
