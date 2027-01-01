"""The plan of an interview: its parts, their minutes, and the questions that fit into them."""

import math
from enum import StrEnum
from itertools import chain, zip_longest

from pydantic import BaseModel, ConfigDict

from app.config import settings

MIN_MINUTES, MAX_MINUTES = 5, 60
MAX_TOPICS = 6
# Below this, a question gets no real answer. Then it is better to ask fewer.
MIN_QUESTION_SECONDS = 60
MIN_PRACTICAL_SECONDS = 25
# What a question with its follow-ups is worth. Drafts aim for this.
GOOD_QUESTION_MINUTES = 2.5


class PartKind(StrEnum):
    opening = "opening"
    topic = "topic"
    practical = "practical"
    closing = "closing"


TITLES = {
    PartKind.opening: "Opening",
    PartKind.topic: "Skills for the job",
    PartKind.practical: "Practical questions",
    PartKind.closing: "Candidate's questions",
}


class Practical(StrEnum):
    """Questions about conditions. Their wording is fixed, so none of them can drift."""

    next_job = "next_job"
    expected_salary = "expected_salary"
    notice_period = "notice_period"
    location = "location"
    working_hours = "working_hours"
    right_to_work = "right_to_work"
    other_offers = "other_offers"
    current_salary = "current_salary"  # not allowed everywhere, so a company must choose it


PRACTICAL_QUESTIONS = {
    Practical.next_job: "What matters most to you in your next job?",
    Practical.expected_salary: "What salary are you hoping for in your next job?",
    Practical.notice_period: "What is your notice period, or when could you start?",
    Practical.location: "Would the location of this job work for you?",
    Practical.working_hours: "Would the working hours of this job suit you?",
    Practical.right_to_work: "Do you already have the right to work in the country of this job, or "
    "would you need a visa?",
    Practical.other_offers: "Is there a date by which you need an answer, for example because of "
    "another offer?",
    Practical.current_salary: "What is your current salary?",
}


class Part(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: PartKind
    title: str
    minutes: int


class PlannedQuestion(BaseModel):
    text: str
    good_answer: str = ""


class PlannedPart(BaseModel):
    kind: PartKind
    title: str
    seconds: int
    questions: list[PlannedQuestion]  # in the order they are asked
    fits: int  # how many of them surely get a turn


class Plan(BaseModel):
    parts: list[PlannedPart]

    @property
    def seconds(self) -> int:
        return sum(part.seconds for part in self.parts)

    @property
    def minutes(self) -> int:
        return math.ceil(self.seconds / 60)


def split(total: int, weights: list[int]) -> list[int]:
    """Divide whole units by weight, with at least one for each. They add up to the total."""
    shares = [1] * len(weights)
    for _ in range(total - len(weights)):
        # To whoever is furthest below what they should have.
        missing = [w * total - s * sum(weights) for w, s in zip(weights, shares, strict=True)]
        behind = missing.index(max(missing))
        shares[behind] += 1
    return shares


def default_parts(minutes: int, practical: int, topics: list[str] | None = None) -> list[Part]:
    """A sensible start, for example 5 + 11 + 2 + 2 minutes out of 20."""
    titles = topics or [TITLES[PartKind.topic]]
    opening = min(5, max(1, minutes // 4))
    closing = 1 if minutes < 20 else 2
    conditions = min(math.ceil(practical * 0.75), max(1, minutes // 5)) if practical else 0
    topic_minutes = minutes - opening - closing - conditions
    parts = [_part(PartKind.opening, opening)]
    shares = split(topic_minutes, [1] * len(titles))
    parts += [
        Part(id=f"topic-{number}", kind=PartKind.topic, title=title, minutes=share)
        for number, (title, share) in enumerate(zip(titles, shares, strict=True), 1)
    ]
    if practical:
        parts.append(_part(PartKind.practical, conditions))
    return [*parts, _part(PartKind.closing, closing)]


def parts_to_draft(minutes: int, practical: int) -> list[Part]:
    """The same, with as many topics as the AI should name. Each gets about 5 minutes."""
    time = first_topic(default_parts(minutes, practical)).minutes
    return default_parts(minutes, practical, [""] * min(MAX_TOPICS, max(1, round(time / 5.5))))


def refit(parts: list[Part], minutes: int, practical: int) -> list[Part]:
    """Keep the company's own plan when the length or the practical questions change."""
    total = sum(part.minutes for part in parts)
    has_practical = any(part.kind == PartKind.practical for part in parts)
    if total == minutes and has_practical == bool(practical):
        return parts
    kept = [part for part in parts if practical or part.kind != PartKind.practical]
    if practical and not has_practical:
        kept.insert(-1, _part(PartKind.practical, max(1, math.ceil(practical * 0.75))))
    while len(kept) > minutes:  # a very short interview has no room for many topics
        kept.pop(max(i for i, part in enumerate(kept) if part.kind == PartKind.topic))
    shares = split(minutes, [part.minutes for part in kept])
    return [
        part.model_copy(update={"minutes": share}) for part, share in zip(kept, shares, strict=True)
    ]


def make_plan(
    parts: list[Part],
    for_everyone: list[dict[str, str]],
    for_one: list[dict[str, str]],
    practical: list[str],
    extra_time: int = 0,
) -> Plan:
    """`extra_time` in percent, for a candidate who needs it."""
    wanted = sum(part.minutes for part in parts) * 60 * (100 + extra_time) // 100
    factor = min(wanted, settings.max_interview_seconds) / (
        sum(part.minutes for part in parts) * 60
    )
    planned = []
    for part in parts:
        seconds = round(part.minutes * 60 * factor)
        if part.kind == PartKind.practical:
            questions, shortest = [{"text": text} for text in practical], MIN_PRACTICAL_SECONDS
        else:
            # Takes turns between the two sets. One after the other, a short part would end before
            # it reached the questions about this candidate's own CV.
            mine = [_of(part, parts, questions) for questions in (for_everyone, for_one)]
            questions = [q for q in chain.from_iterable(zip_longest(*mine)) if q]
            shortest = MIN_QUESTION_SECONDS
        planned.append(
            PlannedPart(
                kind=part.kind,
                title=part.title,
                seconds=seconds,
                questions=[PlannedQuestion.model_validate(question) for question in questions],
                fits=min(len(questions), max(1, seconds // shortest)),
            )
        )
    return Plan(parts=planned)


def practical_texts(chosen: list[str], own: list[str]) -> list[str]:
    return [*(PRACTICAL_QUESTIONS[Practical(key)] for key in chosen), *own]


def first_topic(parts: list[Part]) -> Part:
    return next(part for part in parts if part.kind == PartKind.topic)


def _part(kind: PartKind, minutes: int) -> Part:
    return Part(id=kind, kind=kind, title=TITLES[kind], minutes=minutes)


def _of(part: Part, parts: list[Part], questions: list[dict[str, str]]) -> list[dict[str, str]]:
    """A question whose topic was removed moves to the first one, so that none gets lost."""
    known = {item.id for item in parts}
    home = first_topic(parts).id
    return [
        {"text": question["text"], "good_answer": question["good_answer"]}
        for question in questions
        if (question.get("part") if question.get("part") in known else home) == part.id
    ]
