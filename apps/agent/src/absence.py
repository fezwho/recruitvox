import asyncio

from livekit import rtc
from livekit.agents import AgentSession

from clock import Clock

# How long a candidate who lost the connection has to come back. Our API keeps the room open a
# little longer: SECONDS_TO_COME_BACK in apps/api/app/interview_link.py.
ABSENCE_SECONDS = 180

WELCOME_BACK = (
    "The candidate lost the connection and is back now. Welcome them back in one short sentence, "
    "then repeat your last question in other words."
)


def watch_absence(session: AgentSession, room: rtc.Room, clock: Clock) -> None:
    """Wait for a candidate whose connection dropped, and end the call if they don't return.

    The time they are away doesn't count.
    """
    task: asyncio.Task[None] | None = None

    def left(_: object = None) -> None:
        nonlocal task
        stop()
        clock.pause()
        session.interrupt(force=True)
        task = asyncio.create_task(_give_up(session))

    def returned(_: object) -> None:
        nonlocal task
        if task:
            stop()
            task = None
            clock.resume()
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
