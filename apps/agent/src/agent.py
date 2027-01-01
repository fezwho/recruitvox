import asyncio
import json
from collections.abc import AsyncIterable
from typing import Literal

from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    AutoSubscribe,
    ConversationItemAddedEvent,
    JobContext,
    ModelSettings,
    RunContext,
    TurnHandlingOptions,
    UserTurnExceededEvent,
    cli,
    function_tool,
    inference,
    room_io,
)
from livekit.agents.llm import ChatChunk, ChatContext, Tool
from livekit.agents.worker import ServerEnvOption

from absence import watch_absence
from brief import Assignment
from clock import Clock
from cut_in import (
    CHECK_AFTER_SECONDS,
    DRIFTED,
    PIECE_SECONDS,
    TOO_LONG,
    has_drifted,
)
from faults import Record, watch_faults
from goodbye import ALL_DONE, STOPPED, end_call, end_on_time
from prompt import build_instructions
from recruitvox_api import fetch_assignment, send_transcript
from sample_brief import sample_assignment
from silence import SILENCE_SECONDS, watch_silence

load_dotenv("../../.env.local")

# Must match AGENT_NAME in apps/api/app/interview_link.py.
AGENT_NAME = "recruitvox-interviewer"


class Interviewer(Agent):
    def __init__(self, assignment: Assignment) -> None:
        super().__init__(instructions=build_instructions(assignment))
        self.clock = Clock(assignment.parts)
        self.record = Record()
        self._patience = assignment.patience
        self._drifted_in: object = None  # once per question is enough
        self._ending: asyncio.Task[None] | None = None
        # Of the reply that is being written, and of the last one that was spoken.
        self._writing_part = self._spoken_part = self.clock.step.part.title

    async def on_enter(self) -> None:
        self.session.on("conversation_item_added", self._note_part)

    async def llm_node(
        self, chat_ctx: ChatContext, tools: list[Tool], model_settings: ModelSettings
    ) -> AsyncIterable[ChatChunk]:
        """Put the direction last in every request. Earlier in the conversation it was ignored."""
        self._writing_part = self.clock.step.part.title
        if direction := self.clock.direction:
            chat_ctx = chat_ctx.copy()
            chat_ctx.add_message(role="system", content=direction)
        async for chunk in Agent.default.llm_node(self, chat_ctx, tools, model_settings):
            yield chunk

    def _note_part(self, event: ConversationItemAddedEvent) -> None:
        """An answer belongs to the part of its question, even if the next part has begun."""
        if event.item.type == "message":
            if event.item.role == "assistant":
                self._spoken_part = self._writing_part
            else:
                self.clock.answers += 1
            self.record.parts[event.item.id] = self._spoken_part

    async def on_user_turn_exceeded(self, ev: UserTurnExceededEvent) -> None:
        """They have been speaking for a while. Called again with every piece of a long answer."""
        step = self.clock.step
        if ev.duration + PIECE_SECONDS >= self.clock.longest_answer * self._patience:
            reason = TOO_LONG
        elif (
            self._drifted_in is not step
            and step.part.kind != "closing"
            and await has_drifted(self._last_question(), ev.accumulated_transcript)
        ):
            self._drifted_in = step
            reason = DRIFTED
        else:
            return
        if self.session.agent_state in ("thinking", "speaking"):
            return  # they finished in the meantime, and get a normal reply
        await self.session.generate_reply(
            user_input=ev.transcript,
            instructions=reason,
            allow_interruptions=False,
            tool_choice="none",
        )

    def _last_question(self) -> str:
        said = [item for item in self.chat_ctx.items if item.type == "message"]
        questions = [item.text_content for item in said if item.role == "assistant"]
        return questions[-1] if questions else ""

    @function_tool
    async def move_on(self, ctx: RunContext, reason: Literal["covered", "no_answer"]) -> str:
        """Go to what comes next in the plan. Call this instead of replying.

        Use it when the answers cover the question that is due, or when three follow-ups brought
        nothing new. You then get a new direction.

        Args:
            reason: "covered" when you know what they did, why, and how it ended, or when a
                practical question is answered. "no_answer" when they can't or don't want to answer.
        """
        if self.clock.move_on(covered=reason == "covered"):
            return "Done. The direction has changed, so follow the new one."
        if self.clock.step.part.kind == "closing":
            return "This is the last part. Call end_interview once they have nothing more to ask."
        return "Too early. Ask one more follow-up first, on something you don't know yet."

    @function_tool
    async def end_interview(self, ctx: RunContext) -> None:
        """End the call for good. A goodbye is spoken for you, so don't say one yourself.

        Call this only when the candidate has confirmed that they want to stop, is insulting
        again after you asked them to stay respectful, or has nothing more to say or ask in the
        last part of the interview. If they only sound unsure, ask first.
        """
        ctx.disallow_interruptions()
        await ctx.wait_for_playout()
        # In the background, because ending the call also stops the reply that this tool is part of.
        goodbye = ALL_DONE if self.clock.step.part.kind == "closing" else STOPPED
        self._ending = asyncio.create_task(end_call(ctx.session, goodbye))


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
        session = ctx.primary_session
        history = session.history
    except RuntimeError:
        return  # there was no brief, so the conversation never started
    await send_transcript(real_interview, history, session.userdata)


@server.rtc_session(agent_name=AGENT_NAME, on_session_end=hand_in)
async def interview(ctx: JobContext) -> None:
    real_interview = interview_id(ctx)
    if real_interview:
        try:
            assignment = await fetch_assignment(real_interview)
        except Exception:
            # Without the brief there is no interview. Closing the room tells the candidate.
            await ctx.delete_room()
            raise
    else:
        assignment = sample_assignment()
    agent = Interviewer(assignment)
    clock = agent.clock
    session = AgentSession(
        userdata=agent.record,  # for hand_in, when the agent is gone
        stt=inference.STT(model="assemblyai/assemblyai-stt-3-7-realtime-agent"),
        llm=inference.LLM(model="google/gemma-4-31b-it"),
        tts=inference.TTS(model="fishaudio/s3-pro", voice="fa4c9eb3dccc4806b382b40d61c6b10a"),
        turn_handling=TurnHandlingOptions(
            turn_detection=inference.TurnDetector(version="v1"),
            # More patient than the defaults (0.5 and 3), because candidates pause to think.
            endpointing={
                "min_delay": 0.8 * assignment.patience,
                "max_delay": 5.0 * assignment.patience,
            },
            user_turn_limit={"max_duration": CHECK_AFTER_SECONDS * assignment.patience},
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

    tasks: set[asyncio.Task[None]] = set()

    async def show_progress() -> None:
        """The website shows the part and counts down. Seconds, because clocks can be wrong."""
        part = clock.step.part
        await ctx.room.local_participant.set_attributes(
            {
                "seconds_left": str(round(clock.seconds_left)),
                "part": "Your questions" if part.kind == "closing" else part.title,
            }
        )

    def changed(_: object = None) -> None:
        task = asyncio.create_task(show_progress())
        tasks.add(task)
        task.add_done_callback(tasks.discard)

    async def keep_time() -> None:
        await clock.run()
        await end_on_time(session)

    watch_faults(session)
    watch_silence(session, ctx.room)
    watch_absence(session, ctx.room, clock)
    timekeeper = asyncio.create_task(keep_time())
    session.on("close", lambda _: timekeeper.cancel())
    clock.on_change = changed
    ctx.room.on("participant_connected", changed)  # for someone who comes back
    await show_progress()

    name = f", {assignment.brief.candidate}," if assignment.brief.candidate else ""
    await session.generate_reply(
        instructions=f"Greet the candidate{name} by first name if you know it. Say that you are an "
        "AI interviewer, which job this is for, and that it takes about "
        f"{assignment.minutes} minutes. Then ask if they are ready.",
        tool_choice="none",
    )
    clock.greeted = True


if __name__ == "__main__":
    cli.run_app(server)
