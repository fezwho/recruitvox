"""How often something may happen. Counted in the database, so every copy of the API agrees."""

import ipaddress
from datetime import UTC, datetime, timedelta
from typing import NamedTuple

from fastapi import HTTPException, Request
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import Attempt


class Limit(NamedTuple):
    action: str
    most: int
    within: timedelta
    message: str


_HOUR = timedelta(hours=1)
_DAY = timedelta(days=1)
_LATER = "Too many attempts. Try again in an hour."

# Counted per email and not only per address, because attackers can use many addresses.
LOG_INS = Limit("log_in", 10, timedelta(minutes=15), "Too many attempts. Try again in 15 minutes.")
LOG_INS_FROM = LOG_INS._replace(action="log_in_from", most=100)
SIGN_UPS_FROM = Limit("sign_up_from", 10, _HOUR, _LATER)
# Every sign-up emails an address that somebody typed. This protects our mail account.
SIGN_UPS = Limit("sign_up", 100, _DAY, "RecruitVox takes no more sign-ups today. Try tomorrow.")
CODES = Limit("code", 5, _HOUR, "We already sent several codes. Try again in an hour.")
CODE_GUESSES = Limit("code_guess", 10, _HOUR, _LATER)
RESETS = Limit("reset", 3, _HOUR, _LATER)
RESETS_FROM = Limit("reset_from", 10, _HOUR, _LATER)
# Per company.
DRAFTS = Limit("draft", 50, _DAY, "Your company used its 50 AI drafts for today.")
CVS = Limit("cv", 100, _DAY, "Your company added 100 CVs today. Add more tomorrow.")
EMAILS = Limit("email", 50, _DAY, "Your company sent 50 emails today. Send more tomorrow.")


def use(db: Session, limit: Limit, key: object = "") -> None:
    """Counts one, or refuses. It only counts once the caller commits."""
    name = f"{limit.action}:{key}"
    # One at a time per key. Otherwise many requests at once would all see room for one more.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(name, 0))))
    since = datetime.now(UTC) - limit.within
    db.execute(delete(Attempt).where(Attempt.action == limit.action, Attempt.created_at <= since))
    used = db.scalar(
        select(func.count())
        .select_from(Attempt)
        .where(Attempt.action == limit.action, Attempt.key == str(key))
    )
    if used >= limit.most:
        raise HTTPException(429, limit.message)
    db.add(Attempt(action=limit.action, key=str(key)))
    db.flush()


def forget(db: Session, limit: Limit, key: object) -> None:
    db.execute(delete(Attempt).where(Attempt.action == limit.action, Attempt.key == str(key)))


def address(request: Request) -> str:
    """Where a request comes from. Behind a proxy, uvicorn has to be told to trust that proxy."""
    host = request.client.host if request.client else ""
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return host
    # One home or server usually gets a whole /64 of IPv6 addresses.
    return str(ipaddress.ip_network(f"{ip}/64", strict=False)) if ip.version == 6 else host
