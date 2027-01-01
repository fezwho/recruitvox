import asyncio
import json
import time
from collections.abc import AsyncIterable

from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    AutoSubscribe,
    JobContext,
    ModelSettings,
    RunContext,
    TurnHandlingOptions,
    cli,
    function_tool,
    inference,
    room_io,
)
from livekit.agents.llm import ChatChunk, ChatContext, Tool
from livekit.agents.worker import ServerEnvOption

from absence import watch_absence
from brief import Brief
from clock import end_call, run_clock
from prompt import build_instructions
from recruitvox_api import fetch_brief, send_transcript
from sample_brief import sample_brief
from silence import SILENCE_SECONDS, watch_silence

load_dotenv("../../.env.local")

# Must match AGENT_NAME in apps/api/app/interview_link.py.
AGENT_NAME = "recruitvox-interviewer"

SAMPLE_SECONDS = 240

STOPPED_GOODBYE = "Okay, I'll end the interview here. Thank you for your time today. Goodbye!"


class Interviewer(Agent):
    def __init__(self, brief: Brief, minutes: int) -> None:
        super().__init__(instructions=build_instructions(brief, minutes))
        self._ending: asyncio.Task[None] | None = None
        # What the clock wants from the next reply.
        self.direction = ""

    async def llm_node(
        self, chat_ctx: ChatContext, tools: list[Tool], model_settings: ModelSettings
    ) -> AsyncIterable[ChatChunk]:
        """Put the direction last in every request. Earlier in the conversation it was ignored."""
        if self.direction:
            chat_ctx = chat_ctx.copy()
            chat_ctx.add_message(role="system", content=self.direction)
        async for chunk in Agent.default.llm_node(self, chat_ctx, tools, model_settings):
            yield chunk

    @function_tool
    async def end_interview(self, ctx: RunContext) -> None:
        """End the call for good. A goodbye is spoken for you, so don't say one yourself.

        Call this only when the candidate has confirmed that they want to stop, or is insulting
        again after you asked them to stay respectful. If they only sound unsure, ask first.
        """
        ctx.disallow_interruptions()
        await ctx.wait_for_playout()
        # In the background, because ending the call also stops the reply that this tool is part of.
        self._ending = asyncio.create_task(end_call(ctx.session, STOPPED_GOODBYE))


# Keep a process warm, so the candidate doesn't wait for one to start.
server = AgentServer(num_idle_processes=ServerEnvOption(dev_default=1, prod_default=2))


def interview_id(ctx: JobContext) -> str | None:
    """Set by our API. Local tools start the interviewer without one, and get the sample job."""
    return json.loads(ctx.job.metadata)["interview_id"] if ctx.job.metadata else None


async def hand_in(ctx: JobContext) -> None:
    """Runs after every call, however it ended."""
    real_interview = interview_id(ctx)
    if not real_interview:
        return
    try:
        history = ctx.primary_session.history
    except RuntimeError:
        return  # there was no brief, so the conversation never started
    await send_transcript(real_interview, history)


@server.rtc_session(agent_name=AGENT_NAME, on_session_end=hand_in)
async def interview(ctx: JobContext) -> None:
    real_interview = interview_id(ctx)
    if real_interview:
        try:
            brief, seconds = await fetch_brief(real_interview)
        except Exception:
            # Without the brief there is no interview. Closing the room tells the candidate.
            await ctx.delete_room()
            raise
    else:
        brief, seconds = sample_brief(), SAMPLE_SECONDS
    minutes = max(1, round(seconds / 60))
    agent = Interviewer(brief, minutes)
    session = AgentSession(
        stt=inference.STT(model="assemblyai/assemblyai-stt-3-7-realtime-agent"),
        llm=inference.LLM(model="google/gemma-4-31b-it"),
        tts=inference.TTS(model="fishaudio/s3-pro", voice="fa4c9eb3dccc4806b382b40d61c6b10a"),
        turn_handling=TurnHandlingOptions(
            turn_detection=inference.TurnDetector(version="v1"),
            # More patient than the defaults (0.5 and 3), because candidates pause to think.
            endpointing={"min_delay": 0.8, "max_delay": 5.0},
        ),
        user_away_timeout=SILENCE_SECONDS,
    )

    # The interviewer only listens, so don't spend bandwidth receiving the camera.
    await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)
    await session.start(
        agent=agent,
        room=ctx.room,
        room_options=room_io.RoomOptions(
            text_input=False,  # spoken answers only
            close_on_disconnect=False,  # watch_absence gives them time to come back
            delete_room_on_close=True,  # ends the call for the candidate too
        ),
        # Real candidates agreed to one copy, in RecruitVox. Keep no second one at LiveKit.
        **({"record": False} if real_interview else {}),
    )

    async def leave(_: rtc.RpcInvocationData) -> str:
        session.shutdown(drain=False)
        return ""

    # The Leave button. A closed tab or lost connection doesn't call this.
    ctx.room.local_participant.register_rpc_method("leave", leave)

    clock = asyncio.create_task(run_clock(session, agent, seconds, brief.questions))
    session.on("close", lambda _: clock.cancel())
    watch_silence(session, ctx.room)
    watch_absence(session, ctx.room)

    ends_at = time.monotonic() + seconds

    async def show_time_left() -> None:
        """The website counts down from this. Not an end time, because clocks can be wrong."""
        left = max(0, round(ends_at - time.monotonic()))
        await ctx.room.local_participant.set_attributes({"seconds_left": str(left)})

    # Again for someone who comes back after losing the connection.
    updates: set[asyncio.Task[None]] = set()
    ctx.room.on(
        "participant_connected", lambda _: updates.add(asyncio.create_task(show_time_left()))
    )
    await show_time_left()

    await session.generate_reply(
        instructions=f"Greet the candidate{f', {brief.candidate},' if brief.candidate else ''} by "
        "first name if you know it. Say that you are an AI "
        "interviewer, which job this is for, and that it takes about "
        f"{minutes} minutes. Then ask if they are ready."
    )


if __name__ == "__main__":
    cli.run_app(server)
