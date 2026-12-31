from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import Field
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from app.models import Company, FailedLogin, Role, User
from app.schemas import Email, Input, Name, NewPassword, Output
from app.security import (
    CurrentUser,
    Db,
    end_session,
    hash_password,
    password_matches,
    start_session,
)

router = APIRouter(prefix="/api")

MAX_FAILED_LOGINS = 10
FAILED_LOGIN_WINDOW = timedelta(minutes=15)


class SignUp(Input):
    company_name: Name
    name: Name
    email: Email
    password: NewPassword


class LogIn(Input):
    email: Email
    password: Annotated[str, Field(max_length=128)]


class CompanyOut(Output):
    name: str


class Me(Output):
    id: UUID
    name: str
    email: str
    role: Role
    company: CompanyOut


@router.post("/signup", status_code=201)
def sign_up(body: SignUp, db: Db, response: Response) -> Me:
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
    db.commit()
    return Me.model_validate(user)


@router.post("/login")
def log_in(body: LogIn, db: Db, response: Response) -> Me:
    # Counted per email, not per address, because attackers can use many addresses.
    since = datetime.now(UTC) - FAILED_LOGIN_WINDOW
    failures = db.scalar(
        select(func.count())
        .select_from(FailedLogin)
        .where(FailedLogin.email == body.email, FailedLogin.created_at > since)
    )
    if failures >= MAX_FAILED_LOGINS:
        raise HTTPException(429, "Too many attempts. Try again in 15 minutes.")

    user = db.scalar(select(User).where(User.email == body.email))
    if not password_matches(body.password, user and user.password_hash):
        db.execute(delete(FailedLogin).where(FailedLogin.created_at <= since))
        db.add(FailedLogin(email=body.email))
        db.commit()
        raise HTTPException(401, "Wrong email or password")

    db.execute(delete(FailedLogin).where(FailedLogin.email == body.email))
    start_session(db, response, user)
    db.commit()
    return Me.model_validate(user)


@router.post("/logout", status_code=204)
def log_out(request: Request, response: Response, db: Db) -> None:
    end_session(db, request, response)
    db.commit()


@router.get("/me")
def me(user: CurrentUser) -> Me:
    return Me.model_validate(user)
