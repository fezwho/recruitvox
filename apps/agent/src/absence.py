import asyncio

from livekit import rtc
from livekit.agents import AgentSession

# How long a candidate who lost the connection has to come back.
ABSENCE_SECONDS = 60

WELCOME_BACK = (
    "The candidate lost the connection and is back now. Welcome them back in one short sentence, "
    "then repeat your last question in other words."
)


def watch_absence(session: AgentSession, room: rtc.Room) -> None:
    """Wait for a candidate whose connection dropped, and end the call if they don't return."""
    task: asyncio.Task[None] | None = None

    def left(_: object = None) -> None:
        nonlocal task
        stop()
        session.interrupt(force=True)
        task = asyncio.create_task(_give_up(session))

    def returned(_: object) -> None:
        nonlocal task
        if task:
            stop()
            task = None
            session.generate_reply(instructions=WELCOME_BACK)

    def stop() -> None:
        if task:
            task.cancel()

    def closed(_: object) -> None:
        stop()
        # Hanging up after the goodbye is no lost connection.
        room.off("participant_disconnected", left)
        room.off("participant_connected", returned)

    room.on("participant_disconnected", left)
    room.on("participant_connected", returned)
    session.on("close", closed)
    if not room.remote_participants:  # they were gone before the interviewer arrived
        left()


async def _give_up(session: AgentSession) -> None:
    await asyncio.sleep(ABSENCE_SECONDS)
    session.shutdown(drain=False)
