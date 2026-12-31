"""What fits into an interview: how long it is, and which questions it gets to."""

from dataclasses import dataclass
from itertools import chain, zip_longest

from app.config import settings

# Must match WRAP_UP_SECONDS and MIN_QUESTION_SECONDS in apps/agent/src/clock.py.
WRAP_UP_SECONDS = 45
MIN_QUESTION_SECONDS = 60


@dataclass(frozen=True)
class Plan:
    seconds: int
    questions: list[dict[str, str]]  # in the order they are asked
    fits: int  # how many of them surely get a turn

    @property
    def minutes(self) -> int:
        return round(self.seconds / 60)


def interview_seconds(minutes: int) -> int:
    return min(minutes * 60, settings.max_interview_seconds)


def make_plan(
    minutes: int, for_everyone: list[dict[str, str]], for_one: list[dict[str, str]]
) -> Plan:
    seconds = interview_seconds(minutes)
    # Takes turns between the two sets. One after the other, a short interview would end before
    # it reached the questions about this candidate's own CV.
    pairs = chain.from_iterable(zip_longest(for_everyone, for_one))
    questions = [question for question in pairs if question]
    room = max(1, (seconds - WRAP_UP_SECONDS) // MIN_QUESTION_SECONDS)
    return Plan(seconds=seconds, questions=questions, fits=min(len(questions), room))
