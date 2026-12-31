import asyncio
import json
import logging

from livekit.agents import Agent, AgentSession

logger = logging.getLogger(__name__)

DEFAULT_SECONDS = 240
WRAP_UP_SECONDS = 45

WRAP_UP_NOTE = """\
The interview is almost over. From now on, don't ask any more interview questions, not even a
follow-up. In your next reply, say that the time is nearly up, and ask if the candidate has
something to add or a question about the job. After that, only answer briefly.
"""
GOODBYE = "We've reached the end of our time. Thank you for talking with me today. Goodbye!"


def interview_seconds(metadata: str) -> int:
    """Read the time limit our API set. Local tools start the agent without one."""
    return json.loads(metadata)["interview_seconds"] if metadata else DEFAULT_SECONDS


async def run_clock(session: AgentSession, agent: Agent, seconds: float) -> None:
    """End the interview on time, whatever the LLM or the candidate is doing."""
    await asyncio.sleep(max(seconds - WRAP_UP_SECONDS, 0))
    await wrap_up(agent)
    await asyncio.sleep(min(seconds, WRAP_UP_SECONDS))
    await end_call(session, GOODBYE)


async def wrap_up(agent: Agent) -> None:
    # Added to the conversation, because the model ignored it at the end of the long instructions.
    chat_ctx = agent.chat_ctx.copy()
    chat_ctx.add_message(role="system", content=WRAP_UP_NOTE)
    await agent.update_chat_ctx(chat_ctx)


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
