"""When one of the AI services fails, the candidate hears about it instead of silence."""

import asyncio
import time
from dataclasses import dataclass, field

from livekit.agents import AgentSession, CloseEvent, CloseReason, ErrorEvent

from goodbye import end_call

# A second failure within this time means that trying again doesn't help.
AGAIN_SECONDS = 60

ONE_MOMENT = "I'm sorry, I had a technical problem. One moment, please."
GOODBYE = (
    "I'm sorry, we have a technical problem on our side, so I have to end the call here. "
    "This is not your fault, and the hiring team will see that. Goodbye!"
)


@dataclass
class Record:
    """What our API gets after the call, besides the conversation itself."""

    parts: dict[str, str] = field(default_factory=dict)  # which part each message was said in
    broke_off: bool = False  # a failure on our side ended the call


def watch_faults(session: AgentSession[Record]) -> None:
    """Try once more after a failure, and end the call at the next one.

    LiveKit has already retried by the time it reports a failure as final.
    """
    last = float("-inf")
    task: asyncio.Task[None] | None = None

    def failed(event: ErrorEvent) -> None:
        nonlocal last, task
        kind = getattr(event.error, "type", "")
        # The other helpers, such as the one that hears the end of a turn, have a stand-in.
        if kind not in ("llm_error", "tts_error", "stt_error") or event.error.recoverable:
            return
        if session.userdata.broke_off:
            return
        now = time.monotonic()
        again = now - last < AGAIN_SECONDS
        last = now
        if task:
            task.cancel()
        if again:
            session.userdata.broke_off = True
            task = asyncio.create_task(end_call(session, GOODBYE))
        elif kind != "stt_error":  # LiveKit connects that one again by itself
            task = asyncio.create_task(_try_again(session))

    def closed(event: CloseEvent) -> None:
        if event.reason == CloseReason.ERROR:
            session.userdata.broke_off = True

    session.on("error", failed)
    session.on("close", closed)


async def _try_again(session: AgentSession[Record]) -> None:
    # If the voice is what failed, this fails too, and that ends the call.
    await session.say(ONE_MOMENT)
    session.generate_reply()
