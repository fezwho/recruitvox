"""Passwords, secret links and login sessions, following the OWASP cheat sheets."""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import LoginSession, Role, User

Db = Annotated[Session, Depends(get_db)]

SESSION_LIFETIME = timedelta(days=14)
# The browser only accepts a __Host- cookie over HTTPS (or on localhost) and never shares it with
# subdomains. It must be set with Secure and Path=/.
SESSION_COOKIE = "__Host-session"

_hasher = PasswordHasher(memory_cost=19 * 1024, time_cost=2, parallelism=1)
_DUMMY_HASH = _hasher.hash("nobody has this password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def password_matches(password: str, password_hash: str | None) -> bool:
    """Takes equally long for unknown accounts, so the timing doesn't reveal who has one."""
    try:
        _hasher.verify(password_hash or _DUMMY_HASH, password)
    except VerifyMismatchError:
        return False
    return password_hash is not None


def new_token() -> tuple[str, str]:
    """A secret to hand out, and the hash of it to store."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    # A fast hash is fine here: unlike a password, a random token can't be guessed.
    return hashlib.sha256(token.encode()).hexdigest()


def new_code() -> str:
    """Six digits to type. Easy to guess, so it needs a limit on guesses and a short life."""
    return f"{secrets.randbelow(1_000_000):06}"


def start_session(db: Session, response: Response, user: User) -> None:
    now = datetime.now(UTC)
    db.execute(
        delete(LoginSession).where(LoginSession.user_id == user.id, LoginSession.expires_at <= now)
    )
    token, token_hash = new_token()
    db.add(LoginSession(token_hash=token_hash, user_id=user.id, expires_at=now + SESSION_LIFETIME))
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        path="/",
        secure=True,
        httponly=True,
        samesite="lax",
    )


def end_session(db: Session, request: Request, response: Response) -> None:
    if token := request.cookies.get(SESSION_COOKIE):
        db.execute(delete(LoginSession).where(LoginSession.token_hash == hash_token(token)))
    response.delete_cookie(SESSION_COOKIE, path="/", secure=True, httponly=True, samesite="lax")


def signed_in_user(request: Request, db: Db) -> User:
    """Also lets in people who haven't confirmed their email. Use current_user instead."""
    token = request.cookies.get(SESSION_COOKIE)
    user = token and db.scalar(
        select(User)
        .join(LoginSession, LoginSession.user_id == User.id)
        .where(
            LoginSession.token_hash == hash_token(token),
            LoginSession.expires_at > datetime.now(UTC),
        )
    )
    if not user:
        raise HTTPException(status_code=401, detail="Log in to continue")
    return user


SignedInUser = Annotated[User, Depends(signed_in_user)]


def current_user(user: SignedInUser) -> User:
    if not user.email_confirmed:
        raise HTTPException(status_code=403, detail="Confirm your email first")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def _allow(*roles: Role):
    def check(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Your role doesn't allow this")
        return user

    return check


OwnerUser = Annotated[User, Depends(_allow(Role.owner))]
EditorUser = Annotated[User, Depends(_allow(Role.owner, Role.recruiter))]


def bearer(request: Request) -> str:
    """A secret in the Authorization header, which servers don't write in their logs."""
    scheme, _, secret = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not secret:
        raise HTTPException(status_code=401, detail="This address needs a link or a key")
    return secret


Bearer = Annotated[str, Depends(bearer)]


def interviewer_only(key: Bearer) -> None:
    expected = settings.interviewer_key.encode()
    if not expected or not hmac.compare_digest(key.encode(), expected):
        raise HTTPException(status_code=401, detail="Only for the interviewer")


def same_origin(request: Request) -> None:
    """Refuse changes that another website tries to make with a logged-in person's cookie."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    site = request.headers.get("sec-fetch-site")
    if site is None:  # an old browser, or not a browser
        origin = request.headers.get("origin")
        allowed = origin is None or origin.split("://")[-1] == request.headers.get("host")
    else:
        allowed = site in ("same-origin", "none")
    if not allowed:
        raise HTTPException(status_code=403, detail="Request from another website")
