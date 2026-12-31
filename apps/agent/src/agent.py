import asyncio

from dotenv import load_dotenv
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    AutoSubscribe,
    JobContext,
    RunContext,
    TurnHandlingOptions,
    cli,
    function_tool,
    inference,
    room_io,
)
from livekit.agents.worker import ServerEnvOption

from brief import Brief
from clock import end_call, interview_seconds, run_clock
from prompt import build_instructions
from sample_brief import sample_brief
from silence import SILENCE_SECONDS, watch_silence

load_dotenv("../../.env.local")

# Must match AGENT_NAME in apps/api/app/interviews.py.
AGENT_NAME = "scanner-interviewer"

STOPPED_GOODBYE = "Okay, I'll end the interview here. Thank you for your time today. Goodbye!"


class Interviewer(Agent):
    def __init__(self, brief: Brief, minutes: int) -> None:
        super().__init__(instructions=build_instructions(brief, minutes))
        self._ending: asyncio.Task[None] | None = None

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


@server.rtc_session(agent_name=AGENT_NAME)
async def interview(ctx: JobContext) -> None:
    seconds = interview_seconds(ctx.job.metadata)
    minutes = max(1, round(seconds / 60))
    agent = Interviewer(sample_brief(), minutes)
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
            delete_room_on_close=True,  # ends the call for the candidate too
        ),
    )

    clock = asyncio.create_task(run_clock(session, agent, seconds))
    session.on("close", lambda _: clock.cancel())
    watch_silence(session)
    # The website shows a countdown from this.
    await ctx.room.local_participant.set_attributes({"interview_seconds": str(seconds)})

    await session.generate_reply(
        instructions="Greet the candidate by first name if you know it. Say that you are an AI "
        "interviewer, which job this is for, and that it takes about "
        f"{minutes} minutes. Then ask if they are ready."
    )


if __name__ == "__main__":
    cli.run_app(server)
