import asyncio

from dotenv import load_dotenv
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    AutoSubscribe,
    JobContext,
    TurnHandlingOptions,
    cli,
    inference,
    room_io,
)
from livekit.agents.worker import ServerEnvOption

from clock import interview_seconds, run_clock

load_dotenv("../../.env.local")

# Must match AGENT_NAME in apps/api/app/interviews.py.
AGENT_NAME = "scanner-interviewer"

# Placeholder interview. Real questions come from the company's approved plan in Phase 4.
INSTRUCTIONS = """\
You are the AI interviewer for The Scanner, holding a short spoken practice interview
for a software engineering job. Always be open about being an AI.

How to speak:
- Use plain spoken sentences, without lists or formatting.
- Keep each turn to one or two sentences and ask one question at a time.

How to interview:
- Start with the candidate's background, then go deeper into one project they mention.
- Ask follow-up questions about what they did themselves, why, and what happened.
- Stay neutral. Don't say whether an answer was good or bad, and don't give the answer away.
- If the candidate asks for a question again, rephrase it. If they go off topic, bring them back.
"""


class Interviewer(Agent):
    def __init__(self) -> None:
        super().__init__(instructions=INSTRUCTIONS)


# Keep a process warm, so the candidate doesn't wait for one to start.
server = AgentServer(num_idle_processes=ServerEnvOption(dev_default=1, prod_default=2))


@server.rtc_session(agent_name=AGENT_NAME)
async def interview(ctx: JobContext) -> None:
    seconds = interview_seconds(ctx.job.metadata)
    agent = Interviewer()
    session = AgentSession(
        stt=inference.STT(model="assemblyai/assemblyai-stt-3-7-realtime-agent"),
        llm=inference.LLM(model="google/gemma-4-31b-it"),
        tts=inference.TTS(model="fishaudio/s3-pro", voice="fa4c9eb3dccc4806b382b40d61c6b10a"),
        turn_handling=TurnHandlingOptions(
            turn_detection=inference.TurnDetector(version="v1"),
            # More patient than the defaults (0.5 and 3), because candidates pause to think.
            endpointing={"min_delay": 0.8, "max_delay": 5.0},
        ),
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
    # The website shows a countdown from this.
    await ctx.room.local_participant.set_attributes({"interview_seconds": str(seconds)})

    await session.generate_reply(
        instructions="Greet the candidate, say you are an AI interviewer, and ask if they are ready"
    )


if __name__ == "__main__":
    cli.run_app(server)
