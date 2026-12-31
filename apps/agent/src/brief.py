from dataclasses import dataclass


@dataclass(frozen=True)
class Brief:
    """Everything the interviewer knows before the call starts."""

    company: str
    role: str
    job_description: str
    looking_for: tuple[str, ...]  # what the company cares about, most important first
    questions: tuple[str, ...] = ()  # approved by the company, in the order to ask them
    level: str = ""
    candidate: str = ""
    cv: str = ""
