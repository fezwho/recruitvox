"""Decides when to interrupt a candidate who doesn't stop."""

import asyncio
import logging

from livekit.agents import inference, llm

logger = logging.getLogger(__name__)

# From here on, the interviewer checks whether the answer is still about the question.
CHECK_AFTER_SECONDS = 35
# Speech recognition hands over long speech without pauses in pieces of up to 20 seconds, and we can
# only act on a piece. Waiting for the next one would be later than cutting in a little early.
PIECE_SECONDS = 10
MODEL = "openai/gpt-6-luna-decisions"
# Long but relevant answers got 0.0, and nearly all that had left the question 0.7 and more.
# See tests/long_answers.py.
DRIFT_THRESHOLD = 0.6
CHECK_TIMEOUT_SECONDS = 3

TOO_LONG = """\
The candidate has been talking for a long time and is still speaking, so you are interrupting \
them. Open with a short, friendly interruption in your own words, such as "Let me stop you there \
for a moment" or "Sorry to jump in". Name one point they made in a few words, and ask one short \
question.
"""
DRIFTED = """\
The candidate has moved away from your question and is still speaking, so you are interrupting \
them. Open with a short, friendly interruption in your own words, such as "Let me bring us back" \
or "Sorry to jump in". Then ask your last question again in other words, and more precisely. Don't \
blame them, and don't ask about what they just talked about.
"""
DRIFT = llm.Probability(
    "In this job interview, the candidate has stopped answering the interviewer's question. The "
    "last part of what they said has nothing to do with the question or with the work, situation "
    "or reasons they are describing as an answer. Background, a story, details and side remarks "
    "that lead to or explain the answer are still an answer, however long they are."
)


async def has_drifted(question: str, answer: str) -> bool:
    """If the check fails, they may keep talking. Cutting off a good answer is worse."""
    try:
        async with asyncio.timeout(CHECK_TIMEOUT_SECONDS):
            return await drift(question, answer) >= DRIFT_THRESHOLD
    except Exception as error:
        logger.warning("Could not check whether the answer drifted: %s", type(error).__name__)
        return False


async def drift(question: str, answer: str) -> float:
    """How likely it is that they no longer answer the question, from 0 to 1."""
    result = await inference.DecisionModel(MODEL).evaluate(
        input=f"Interviewer: {question}\n\nCandidate, still speaking: {answer}",
        decisions={"drifted": DRIFT},
    )
    return result.results["drifted"].value
