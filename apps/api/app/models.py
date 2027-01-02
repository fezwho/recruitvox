import uuid
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    BigInteger,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.plan import Part, PartKind, Plan, make_plan, practical_texts


class Base(DeclarativeBase):
    # Fixed names, so that later migrations can refer to a constraint.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class Role(StrEnum):
    owner = "owner"
    recruiter = "recruiter"
    viewer = "viewer"


class Level(StrEnum):
    junior = "junior"
    mid = "mid"
    senior = "senior"


def _enum(enum: type[StrEnum]) -> Enum:
    """Stored as text with a check, because a real Postgres enum is hard to change later."""
    return Enum(enum, native_enum=False, create_constraint=True, length=20, name=enum.__name__)


def _company_id() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), index=True)


def _created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class HasQuestions:
    """Interview questions, and whether a person approved exactly these ones."""

    # In the order to ask them: [{"part": the ID of a part of the plan, "text", "good_answer"}]
    questions: Mapped[list[dict[str, str]]] = mapped_column(
        JSONB, default=list, server_default="[]"
    )
    questions_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def approved(self) -> bool:
        return self.questions_approved_at is not None


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = _created_at()


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID] = _company_id()
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(320), unique=True)  # always lowercase
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[Role] = mapped_column(_enum(Role))
    # Until then the account can't do anything, so nobody can use somebody else's address.
    email_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created_at()

    company: Mapped[Company] = relationship(lazy="joined", innerjoin=True)

    @property
    def email_confirmed(self) -> bool:
        return self.email_confirmed_at is not None


class LoginSession(Base):
    __tablename__ = "login_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Purpose(StrEnum):
    confirm = "confirm"  # a code to type, to confirm the address
    reset = "reset"  # a link, to choose a new password


class EmailSecret(Base):
    """Something we emailed to a person, who proves with it that the address is theirs."""

    __tablename__ = "email_secrets"

    # Only the newest one of each kind works.
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    purpose: Mapped[Purpose] = mapped_column(_enum(Purpose), primary_key=True)
    secret_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Attempt(Base):
    """One use of something that limits.py allows only so often."""

    __tablename__ = "attempts"
    __table_args__ = (Index("ix_attempts_action_key", "action", "key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    action: Mapped[str] = mapped_column(String(20))
    key: Mapped[str] = mapped_column(String(320))  # an email, an address, or an ID
    created_at: Mapped[datetime] = _created_at()


class TeamInvite(Base):
    __tablename__ = "team_invites"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID] = _company_id()
    email: Mapped[str] = mapped_column(String(320))
    role: Mapped[Role] = mapped_column(_enum(Role))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    company: Mapped[Company] = relationship()


class Job(HasQuestions, Base):
    __tablename__ = "jobs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID] = _company_id()
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)
    level: Mapped[Level] = mapped_column(_enum(Level))
    interview_minutes: Mapped[int]
    # What the company looks for, in its own order: [{"text": ..., "importance": ...}]
    looking_for: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    # Plan parts in order, as in plan.py. Their minutes always add up to interview_minutes.
    parts: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    # Questions about conditions: the chosen ones from plan.py, and some of the company's own.
    practical: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")
    practical_own: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")
    # How the team works, for questions and scores about working together. Candidates don't see it.
    team_values: Mapped[str] = mapped_column(Text, default="", server_default="")
    # What candidates may know, such as the pay range. The interviewer can't answer anything else.
    tell_candidates: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Candidate(HasQuestions, Base):
    __tablename__ = "candidates"
    __table_args__ = (UniqueConstraint("job_id", "email"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID] = _company_id()
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(320))  # always lowercase
    cv_key: Mapped[str] = mapped_column(String(200))  # where storage.py keeps the original file
    cv_text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = _created_at()

    job: Mapped[Job] = relationship()
    interview: Mapped["Interview | None"] = relationship(lazy="selectin", viewonly=True)

    @property
    def ready(self) -> bool:
        """The gate: without this, no interview link may be made for the candidate."""
        return self.approved and self.job.approved

    @property
    def plan(self) -> Plan:
        return self.plan_with()

    def plan_with(self, extra_time: int = 0) -> Plan:
        job = self.job
        return make_plan(
            [Part.model_validate(part) for part in job.parts],
            job.questions,
            self.questions,
            practical_texts(job.practical, job.practical_own),
            extra_time,
        )


class InterviewState(StrEnum):
    invited = "invited"  # has a link, hasn't started
    live = "live"
    interrupted = "interrupted"  # started, but never came to an end. The link still works
    finished = "finished"
    expired = "expired"


class ReportState(StrEnum):
    writing = "writing"
    ready = "ready"
    missing = "missing"  # it failed, or the server stopped halfway


# Writing takes well under a minute. After this long, nobody is working on it any more.
REPORT_TIMEOUT = timedelta(minutes=5)


class Interview(Base):
    """One candidate's interview, from the link to the transcript."""

    __tablename__ = "interviews"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID] = _company_id()
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), unique=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    minutes: Mapped[int]  # as planned for this candidate, with any extra time
    # The job, CV and approved questions as they were when the link was made, so that a later
    # edit can't put something unapproved into the interview.
    brief: Mapped[dict[str, Any]] = mapped_column(JSONB, deferred=True)
    starts: Mapped[int] = mapped_column(default=0)
    consented_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # A failure on our side ended the call, which is no fault of the candidate.
    broke_off: Mapped[bool] = mapped_column(default=False, server_default=false())
    # [{"speaker": "interviewer" or "candidate", "text", "at", "part": its title}]
    transcript: Mapped[list[dict[str, str]] | None] = mapped_column(JSONB, deferred=True)

    # Whether the candidate's browser could check the video. "No moments" means little without it.
    watched: Mapped[bool] = mapped_column(default=False, server_default=false())

    # What scoring.py makes of the transcript. Written once, so nobody can ask again until they like
    # the scores.
    report: Mapped[dict[str, Any] | None] = mapped_column(JSONB, deferred=True)
    report_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    report_written_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    score: Mapped[float | None]  # the overall one from the report, for lists

    recordings: Mapped[list["Recording"]] = relationship(
        order_by="Recording.started_at", viewonly=True
    )
    moments: Mapped[list["Moment"]] = relationship(order_by="Moment.at", viewonly=True)

    @property
    def state(self) -> InterviewState:
        now = datetime.now(UTC)
        if self.finished_at:
            return InterviewState.finished
        # The extra minutes cover joining, being away with the clock stopped, and the goodbye.
        if self.started_at and now < self.started_at + timedelta(minutes=self.minutes + 10):
            return InterviewState.live
        if now >= self.expires_at:
            return InterviewState.expired
        return InterviewState.interrupted if self.started_at else InterviewState.invited

    @property
    def progress(self) -> list[dict[str, Any]]:
        """Which parts of the plan the candidate got to. The end is not worth mentioning."""
        reached = {
            turn.get("part") for turn in self.transcript or [] if turn["speaker"] == "candidate"
        }
        return [
            {"title": part["title"], "reached": part["title"] in reached}
            for part in self.brief.get("parts", [])
            if part["kind"] != PartKind.closing
        ]

    @property
    def report_state(self) -> ReportState | None:
        if not self.finished_at:
            return None
        if self.report_written_at:
            return ReportState.ready
        started = self.report_started_at
        if started and datetime.now(UTC) < started + REPORT_TIMEOUT:
            return ReportState.writing
        return ReportState.missing


class Recording(Base):
    """One video file. An interview has several when the candidate had to join again."""

    __tablename__ = "recordings"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    interview_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), index=True
    )
    key: Mapped[str] = mapped_column(String(200))  # where storage.py keeps the file
    media_type: Mapped[str] = mapped_column(String(20))
    size: Mapped[int] = mapped_column(BigInteger, default=0)
    started_at: Mapped[datetime] = _created_at()


class MomentKind(StrEnum):
    looked_away = "looked_away"  # once, for long
    same_place = "same_place"  # several short looks in the same direction
    no_face = "no_face"
    another_face = "another_face"
    left_page = "left_page"


class Moment(Base):
    """Something for a person to look at in the recording. It proves nothing, and never scores."""

    __tablename__ = "moments"

    # Chosen by the browser, so that sending the same moment twice saves it once.
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    interview_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[MomentKind] = mapped_column(String(20))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    seconds: Mapped[int]
