from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response
from pydantic import Field, StringConstraints
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import limits, mail
from app.models import Company, EmailSecret, LoginSession, Purpose, Role, User
from app.schemas import Email, Input, Name, NewPassword, Output
from app.security import (
    Db,
    SignedInUser,
    end_session,
    hash_password,
    hash_token,
    new_code,
    new_token,
    password_matches,
    start_session,
)

router = APIRouter(prefix="/api")

CODE_LIFETIME = timedelta(minutes=30)
RESET_LIFETIME = timedelta(hours=1)


class SignUp(Input):
    company_name: Name
    name: Name
    email: Email
    password: NewPassword


class LogIn(Input):
    email: Email
    password: Annotated[str, Field(max_length=128)]


class Code(Input):
    code: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{6}$")]


class Forgot(Input):
    email: Email


class ResetToken(Input):
    token: str


class Reset(ResetToken):
    password: NewPassword


class CompanyOut(Output):
    name: str


class Me(Output):
    id: UUID
    name: str
    email: str
    email_confirmed: bool
    role: Role
    company: CompanyOut


class Sent(Output):
    emailed: mail.Delivery


class ResetPreview(Output):
    email: str


@router.post("/signup", status_code=201)
def sign_up(body: SignUp, request: Request, db: Db, response: Response) -> Sent:
    limits.use(db, limits.SIGN_UPS_FROM, limits.address(request))
    # So that refused ones count too. They tell a stranger which emails have an account.
    db.commit()
    limits.use(db, limits.SIGN_UPS)
    let_go_of_unconfirmed(db, body.email)
    user = User(
        company=Company(name=body.company_name),
        name=body.name,
        email=body.email,
        password_hash=hash_password(body.password),
        role=Role.owner,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        raise HTTPException(409, "This email already has an account. Log in instead.") from exc
    start_session(db, response, user)
    return _send_code(db, user)


@router.post("/confirm/send")
def send_code(user: SignedInUser, db: Db) -> Sent:
    if user.email_confirmed:
        raise HTTPException(409, "Your email is already confirmed")
    return _send_code(db, user)


@router.post("/confirm", status_code=204)
def confirm(body: Code, user: SignedInUser, db: Db) -> None:
    """Needs a login, so a person who gets a stranger's code can't confirm it by accident."""
    limits.use(db, limits.CODE_GUESSES, user.id)
    db.commit()  # so that a wrong guess counts
    found = db.scalar(
        delete(EmailSecret)
        .where(
            EmailSecret.secret_hash == _code_hash(user, body.code),
            EmailSecret.expires_at > datetime.now(UTC),
        )
        .returning(EmailSecret.user_id)
    )
    if not found:
        raise HTTPException(422, "This code is wrong or has expired")
    user.email_confirmed_at = datetime.now(UTC)
    db.commit()


@router.post("/login")
def log_in(body: LogIn, request: Request, db: Db, response: Response) -> Me:
    limits.use(db, limits.LOG_INS_FROM, limits.address(request))
    limits.use(db, limits.LOG_INS, body.email)
    db.commit()  # so that a wrong password counts
    user = db.scalar(select(User).where(User.email == body.email))
    if not password_matches(body.password, user and user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    limits.forget(db, limits.LOG_INS, body.email)
    start_session(db, response, user)
    db.commit()
    return Me.model_validate(user)


@router.post("/password/forgot", status_code=204)
def forgot_password(body: Forgot, request: Request, db: Db, background: BackgroundTasks) -> None:
    """Answers the same for every address, so nobody learns who has an account."""
    limits.use(db, limits.RESETS_FROM, limits.address(request))
    limits.use(db, limits.RESETS, body.email)
    if user := db.scalar(select(User).where(User.email == body.email)):
        token, token_hash = new_token()
        _replace_secret(db, user, Purpose.reset, token_hash, RESET_LIFETIME)
        # Afterwards, because waiting for the mail server would give the account away.
        background.add_task(mail.send_password_reset, to=user.email, token=token)
    db.commit()


@router.post("/password/reset/preview")
def preview_reset(body: ResetToken, db: Db) -> ResetPreview:
    return ResetPreview(email=_get_reset(db, body.token).email)


@router.post("/password/reset", status_code=204)
def reset_password(body: Reset, db: Db, background: BackgroundTasks) -> None:
    user = _get_reset(db, body.token)
    user.password_hash = hash_password(body.password)
    # They opened a link we emailed, which proves the same as a code.
    user.email_confirmed_at = user.email_confirmed_at or datetime.now(UTC)
    # Whoever knew the old password is out.
    db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
    db.execute(delete(EmailSecret).where(EmailSecret.user_id == user.id))
    limits.forget(db, limits.LOG_INS, user.email)
    background.add_task(mail.send_password_changed, to=user.email)
    db.commit()


@router.post("/logout", status_code=204)
def log_out(request: Request, response: Response, db: Db) -> None:
    end_session(db, request, response)
    db.commit()


@router.get("/me")
def me(user: SignedInUser) -> Me:
    return Me.model_validate(user)


def let_go_of_unconfirmed(db: Session, email: str) -> None:
    """A mistyped or stolen address must not keep its real owner out."""
    # Only people who sign up start unconfirmed, so they are alone in an empty company.
    db.execute(
        delete(Company).where(
            Company.id.in_(
                select(User.company_id).where(
                    User.email == email, User.email_confirmed_at.is_(None)
                )
            )
        )
    )


def _send_code(db: Session, user: User) -> Sent:
    limits.use(db, limits.CODES, user.id)
    code = new_code()
    _replace_secret(db, user, Purpose.confirm, _code_hash(user, code), CODE_LIFETIME)
    email = user.email
    db.commit()
    minutes = int(CODE_LIFETIME.total_seconds() // 60)
    return Sent(emailed=mail.send_code(to=email, code=code, minutes=minutes))


def _code_hash(user: User, code: str) -> str:
    return hash_token(f"{user.id} {code}")


def _replace_secret(
    db: Session, user: User, purpose: Purpose, secret_hash: str, lifetime: timedelta
) -> None:
    db.merge(
        EmailSecret(
            user_id=user.id,
            purpose=purpose,
            secret_hash=secret_hash,
            expires_at=datetime.now(UTC) + lifetime,
        )
    )


def _get_reset(db: Session, token: str) -> User:
    # Locked, so that one link can't set two passwords.
    user = db.scalar(
        select(User)
        .join(EmailSecret, EmailSecret.user_id == User.id)
        .where(
            EmailSecret.purpose == Purpose.reset,
            EmailSecret.secret_hash == hash_token(token),
            EmailSecret.expires_at > datetime.now(UTC),
        )
        .with_for_update(of=EmailSecret)
    )
    if not user:
        raise HTTPException(404, "This link has expired or was already used")
    return user
