from dataclasses import dataclass


@dataclass(frozen=True)
class Brief:
    """Everything the interviewer knows before the call starts."""

    company: str
    role: str
    job_description: str
    looking_for: tuple[str, ...]  # what the company cares about, most important first
    level: str = ""
    team_values: str = ""  # how the team works. Candidates never hear this
    tell_candidates: str = ""  # what it may answer with, such as the pay range
    current_salary: bool = False  # whether the company chose to ask about it
    candidate: str = ""
    cv: str = ""


@dataclass(frozen=True)
class Part:
    """One part of the plan that the company approved."""

    kind: str  # opening, topic, practical or closing
    title: str
    seconds: float
    questions: tuple[str, ...] = ()  # in the order to ask them
    fits: int = 0  # how many of them have enough time


@dataclass(frozen=True)
class Assignment:
    brief: Brief
    parts: tuple[Part, ...]
    extra_time: int = 0  # in percent, for a candidate who needs it

    @property
    def minutes(self) -> int:
        return max(1, round(sum(part.seconds for part in self.parts) / 60))

    @property
    def patience(self) -> float:
        """Somebody who needs more time also needs longer before we speak."""
        return 1 + self.extra_time / 100
