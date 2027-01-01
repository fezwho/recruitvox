"""The end of a call, whoever decides on it."""

import asyncio
import logging
import time

from livekit.agents import AgentSession

logger = logging.getLogger(__name__)

TIME_IS_UP = "We've reached the end of our time. Thank you for talking with me today. Goodbye!"
CUT_IN = (
    "I'm sorry to interrupt, but we've reached the end of our time. "
    "Thank you for talking with me today. Goodbye!"
)
ALL_DONE = "Then that's everything from my side. Thank you for talking with me today. Goodbye!"
STOPPED = "Okay, I'll end the interview here. Thank you for your time today. Goodbye!"

# How long the last sentence of either side may take after the time is up.
LAST_WORDS_SECONDS = 15


async def end_on_time(session: AgentSession) -> None:
    """Say goodbye at the first quiet moment, and cut in politely if there is none."""
    latest = time.monotonic() + LAST_WORDS_SECONDS
    while busy(session) and time.monotonic() < latest:
        await asyncio.sleep(0.1)
    await end_call(session, CUT_IN if session.user_state == "speaking" else TIME_IS_UP)


def busy(session: AgentSession) -> bool:
    return session.user_state == "speaking" or session.agent_state in ("thinking", "speaking")


async def end_call(session: AgentSession, goodbye: str) -> None:
    # Stop listening first, so a late answer can't trigger another reply after the goodbye.
    session.input.set_audio_enabled(False)
    try:
        await session.interrupt(force=True)
        await session.say(goodbye, allow_interruptions=False)
    except Exception:
        # A failed goodbye must not leave the call running and using credits.
        logger.exception("Could not say goodbye")
    session.shutdown(drain=False)
