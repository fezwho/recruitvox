import asyncio

from livekit import rtc
from livekit.agents import AgentSession, UserStateChangedEvent

from goodbye import end_call

# How long nobody speaks before the first check-in, and between check-ins.
SILENCE_SECONDS = 20

CHECK_INS = (
    "Take your time. I can also repeat the question if that helps.",
    "I can't hear you at the moment. Could you check that your microphone is on?",
)
GOODBYE = (
    "I still can't hear you, so I'll end the interview here. "
    "The hiring team can help you find another time. Goodbye!"
)


def watch_silence(session: AgentSession, room: rtc.Room) -> None:
    """Check in when the candidate goes quiet, and end the call if they never come back."""
    task: asyncio.Task[None] | None = None

    def stop(_: object = None) -> None:
        if task:
            task.cancel()

    def on_state_changed(event: UserStateChangedEvent) -> None:
        nonlocal task
        stop()
        if event.new_state == "away":
            task = asyncio.create_task(_check_in(session))

    session.on("user_state_changed", on_state_changed)
    session.on("close", stop)
    room.on("participant_disconnected", stop)  # absence.py takes over


async def _check_in(session: AgentSession) -> None:
    for line in CHECK_INS:
        await session.say(line)
        await asyncio.sleep(SILENCE_SECONDS)
    # Shielded, because a late sound must not cancel the goodbye halfway and leave the call open.
    await asyncio.shield(end_call(session, GOODBYE))
