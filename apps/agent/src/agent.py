from pathlib import Path

from dotenv import load_dotenv
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    TurnHandlingOptions,
    cli,
    inference,
)

load_dotenv(Path(__file__).parent.parent / ".env.local")

AGENT_NAME = "scanner-interviewer"

# Phase 0 placeholder. Real questions come from the company's approved plan in Phase 4.
INSTRUCTIONS = """\
You are the AI interviewer for The Scanner, holding a spoken job interview.
Always be open about being an AI.
Speak in plain sentences without lists or formatting.
Keep each turn to one or two sentences and ask one question at a time.
"""


class Interviewer(Agent):
    def __init__(self) -> None:
        super().__init__(instructions=INSTRUCTIONS)


server = AgentServer()


@server.rtc_session(agent_name=AGENT_NAME)
async def interview(ctx: JobContext) -> None:
    session = AgentSession(
        stt=inference.STT(model="assemblyai/assemblyai-stt-3-7-realtime-agent"),
        llm=inference.LLM(model="google/gemma-4-31b-it"),
        tts=inference.TTS(model="fishaudio/s3-pro", voice="fa4c9eb3dccc4806b382b40d61c6b10a"),
        turn_handling=TurnHandlingOptions(turn_detection=inference.TurnDetector(version="v1")),
    )
    await session.start(agent=Interviewer(), room=ctx.room)
    await session.generate_reply(
        instructions="Greet the candidate, say you are an AI interviewer, and ask if they are ready"
    )


if __name__ == "__main__":
    cli.run_app(server)
