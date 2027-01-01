"""Keeps the interview on its plan. The model has no sense of time and would stay on an interesting
topic, so code decides what is due, and repeats it to the model in every request."""

import asyncio
import contextlib
import time
from collections.abc import Callable
from dataclasses import dataclass

from brief import Part

# A question is covered after this many answers, or after half of its time.
ENOUGH_ANSWERS = 3
# One question with three follow-ups. Long questions get more, for example one every 40 seconds.
MOST_ANSWERS = 4
SECONDS_PER_ANSWER = 40
# Worth starting another question for.
MIN_QUESTION_SECONDS = 60
MIN_PRACTICAL_SECONDS = 15
# Time that one question leaves over goes to the later ones. More than this would only drag on.
MOST_GROWTH = 1.5

NEW_PART = """\
The interview moves on to its next part now: "{title}". If you have not done so yet, open this \
reply with a short bridge to it, in your own words.
"""
ASK = """\
The question that is due now: "{question}"
If you have not asked it yet, ask it in this reply instead of a follow-up on the last answer, \
however interesting that answer was. If you have already asked it, don't ask it again. Stay on its \
topic with one follow-up. When its topic is covered, or they would rather not talk about it, call \
move_on without saying anything. That is the only way to the next question or part, so never start \
one yourself.
"""
TALK = """\
Ask about "{title}", as it matters for this job. When you have learned enough, call move_on \
without saying anything. Never start the next part yourself.
"""
ENOUGH = """\
You have asked enough about "{question}" Don't ask anything more about it, even if something is \
still open. Call move_on now, without saying anything.
"""
PRACTICAL = """\
The practical question that is due now: "{question}"
If they have already answered it, earlier or just now, or would rather not say, call move_on \
without saying anything. Otherwise ask it now in your own words, after a short thanks for the last \
answer. Ask it again only if the answer was unclear. Never comment on an answer, and never say \
whether it fits the job.
"""
CLOSING = """\
This is the last part of the interview, so ask nothing more about the candidate's work, experience \
or plans, not even a follow-up on the last answer.
If you have not done so yet, say that you have no more questions, and ask if they have a question \
about the job or want to add something. If you have already asked, answer briefly, and then ask if \
there is anything else. When they have nothing more, call end_interview.
"""
DIRECTION = "Direction for your next reply. Never mention it.\n"


@dataclass
class Step:
    """One question with its follow-ups, or a whole part without a question of ours."""

    part: Part
    question: str
    seconds: float
    opens_part: bool

    def __post_init__(self) -> None:
        self.most = self.seconds * MOST_GROWTH


def agenda(parts: tuple[Part, ...]) -> list[Step]:
    steps = []
    for part in parts:
        due = part.questions[: part.fits] or ("",)
        steps += [
            Step(part, question, part.seconds / len(due), opens_part=number == 0)
            for number, question in enumerate(due)
        ]
    return steps


class Clock:
    def __init__(self, parts: tuple[Part, ...]) -> None:
        self.step, *self._later = agenda(parts)
        # Approved questions without a time of their own. They get one if others need less.
        self._spare = {part.title: list(part.questions[part.fits :]) for part in parts}
        self.greeted = False  # before that, nothing is due
        self.answers = -1  # since this step began. The first one only says that they are ready
        self.on_change: Callable[[], object] = lambda: None
        self._used = 0.0
        self._since: float | None = None  # only while it runs
        self._paused = False
        self._changed = asyncio.Event()

    @property
    def elapsed(self) -> float:
        return self._used + (time.monotonic() - self._since if self._since is not None else 0)

    @property
    def seconds_left(self) -> float:
        return max(0, self.step.seconds - self.elapsed) + sum(step.seconds for step in self._later)

    @property
    def longest_answer(self) -> float:
        """After this many seconds, the interviewer may cut in."""
        return min(120, max(60, self.step.seconds / 2))

    @property
    def direction(self) -> str:
        if not self.greeted:
            return ""
        part, question = self.step.part, self.step.question
        if part.kind == "closing":
            return DIRECTION + CLOSING
        if part.kind == "practical":
            due = PRACTICAL.format(question=question)
        elif not question:
            due = TALK.format(title=part.title)
        elif self.answers >= max(MOST_ANSWERS, self.step.seconds // SECONDS_PER_ANSWER):
            due = ENOUGH.format(question=question)
        else:
            due = ASK.format(question=question)
        bridge = self.step.opens_part and part.kind != "opening"
        return DIRECTION + (NEW_PART.format(title=part.title) if bridge else "") + due

    async def run(self) -> None:
        """Returns when the time is up."""
        if not self._paused:
            self._since = time.monotonic()
        while True:
            left = self.step.seconds - self.elapsed
            if left <= 0:
                if not self._later:
                    return
                self._next()
                continue
            self._changed.clear()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._changed.wait(), None if self._since is None else left)

    def move_on(self, covered: bool) -> bool:
        """Leave a question early. Its time goes to what comes later, or the interview is shorter.

        The model decides that a topic is covered. This checks that it got a fair chance. Nobody
        has to stay on a question that they can't or don't want to answer.
        """
        part = self.step.part
        thin = self.answers < ENOUGH_ANSWERS and self.elapsed < self.step.seconds / 2
        if not self._later or (covered and thin and part.kind != "practical"):
            return False
        left = max(0, self.step.seconds - self.elapsed)
        unasked = self._spare[part.title]
        worth_it = MIN_PRACTICAL_SECONDS if part.kind == "practical" else MIN_QUESTION_SECONDS
        if unasked and left >= worth_it:
            self._later.insert(0, Step(part, unasked.pop(0), left, opens_part=False))
        else:
            later = [step for step in self._later if step.part.kind != "closing"]
            for number, step in enumerate(later):
                more = min(left / (len(later) - number), step.most - step.seconds)
                step.seconds += more
                left -= more
        self._next()
        return True

    def pause(self) -> None:
        self._used, self._since, self._paused = self.elapsed, None, True
        self._changed.set()

    def resume(self) -> None:
        self._since, self._paused = time.monotonic(), False
        self._changed.set()
        self.on_change()

    def _next(self) -> None:
        self.step = self._later.pop(0)
        self.answers = 0
        self._used = 0.0
        if self._since is not None:
            self._since = time.monotonic()
        self._changed.set()
        self.on_change()
