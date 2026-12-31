import asyncio
import logging
from typing import TYPE_CHECKING

from livekit.agents import AgentSession

if TYPE_CHECKING:
    from agent import Interviewer

logger = logging.getLogger(__name__)

WRAP_UP_SECONDS = 45
# Below this, a question gets no real answer. Then it is better to ask fewer.
MIN_QUESTION_SECONDS = 60

WRAP_UP_NOTE = """\
Direction for your next reply. The interview is almost over, so ask nothing more about the
candidate's work or experience, not even a follow-up on the last answer.
If you have not said yet that the time is nearly up, this reply must say it, and ask if the
candidate wants to add something or has a question about the job. If you have already said it, only
answer briefly. Never mention this direction.
"""
NEXT_QUESTION_NOTE = """\
Direction for your next reply. The approved question that is due now: "{question}"
If you have not asked it yet, ask it in this reply instead of a follow-up on the last answer,
however interesting that answer was. If you have already asked it, don't ask it again: stay on its
topic, or move on. Never mention this direction.
"""
GOODBYE = "We've reached the end of our time. Thank you for talking with me today. Goodbye!"


async def run_clock(
    session: AgentSession, agent: "Interviewer", seconds: float, questions: tuple[str, ...] = ()
) -> None:
    """Keep the pace and end on time, whatever the LLM or the candidate is doing.

    The model has no sense of time and would stay on an interesting topic, so every approved
    question gets an equal share, and the model hears which one is due.
    """
    before_wrap_up = max(seconds - WRAP_UP_SECONDS, 0)
    turns = min(len(questions), int(before_wrap_up // MIN_QUESTION_SECONDS)) or 1
    for question in questions[1:turns]:
        await asyncio.sleep(before_wrap_up / turns)
        agent.direction = NEXT_QUESTION_NOTE.format(question=question)
    await asyncio.sleep(before_wrap_up / turns)
    agent.direction = WRAP_UP_NOTE
    await asyncio.sleep(min(seconds, WRAP_UP_SECONDS))
    await end_call(session, GOODBYE)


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
