from datetime import UTC, datetime, timedelta
from functools import partial
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from app import limits, mail
from app.accounts import Me, let_go_of_unconfirmed
from app.models import Company, Role, TeamInvite, User
from app.schemas import Email, Input, Name, NewPassword, Output
from app.security import (
    CurrentUser,
    Db,
    OwnerUser,
    hash_password,
    hash_token,
    new_token,
    start_session,
)

router = APIRouter(prefix="/api")

INVITE_LIFETIME = timedelta(days=7)


class Member(Output):
    id: UUID
    name: str
    email: str
    role: Role


class Invite(Output):
    id: UUID
    email: str
    role: Role
    expires_at: datetime


class NewInvite(Input):
    email: Email
    role: Role


class CreatedInvite(Invite):
    token: str  # shown once, because only its hash is stored
    emailed: mail.Delivery


class RoleChange(Input):
    role: Role


class InviteToken(Input):
    token: str


class InvitePreview(Output):
    company_name: str
    email: str
    role: Role


class Join(InviteToken):
    name: Name
    password: NewPassword


@router.get("/team")
def list_members(user: CurrentUser, db: Db) -> list[Member]:
    members = db.scalars(
        select(User).where(User.company_id == user.company_id).order_by(User.created_at, User.id)
    )
    return [Member.model_validate(member) for member in members]


@router.patch("/team/{member_id}")
def change_role(member_id: UUID, body: RoleChange, user: OwnerUser, db: Db) -> Member:
    member = _get_member(db, user, member_id)
    if body.role != Role.owner:
        _keep_an_owner(db, member)
    member.role = body.role
    db.commit()
    return Member.model_validate(member)


@router.delete("/team/{member_id}", status_code=204)
def remove_member(member_id: UUID, user: OwnerUser, db: Db) -> None:
    member = _get_member(db, user, member_id)
    _keep_an_owner(db, member)
    db.delete(member)
    db.commit()


@router.get("/invites")
def list_invites(user: OwnerUser, db: Db) -> list[Invite]:
    invites = db.scalars(
        select(TeamInvite)
        .where(TeamInvite.company_id == user.company_id, TeamInvite.expires_at > datetime.now(UTC))
        .order_by(TeamInvite.expires_at)
    )
    return [Invite.model_validate(invite) for invite in invites]


@router.post("/invites", status_code=201)
def create_invite(body: NewInvite, user: OwnerUser, db: Db) -> CreatedInvite:
    limits.use(db, limits.EMAILS, user.company_id)
    taken = select(User.id).where(User.email == body.email, User.email_confirmed_at.is_not(None))
    if db.scalar(taken):
        raise HTTPException(409, "This email already has an account")
    # A new link for the same person replaces the old one.
    db.execute(
        delete(TeamInvite).where(
            TeamInvite.company_id == user.company_id, TeamInvite.email == body.email
        )
    )
    token, token_hash = new_token()
    invite = TeamInvite(
        company_id=user.company_id,
        email=body.email,
        role=body.role,
        token_hash=token_hash,
        expires_at=datetime.now(UTC) + INVITE_LIFETIME,
    )
    db.add(invite)
    send = partial(
        mail.send_team_invite,
        to=invite.email,
        company=user.company.name,
        role=invite.role,
        until=invite.expires_at,
        token=token,
        invited_by=user.name,
        reply_to=user.email,
    )
    db.commit()
    emailed = send()  # after saving, so that nobody gets a link that doesn't exist
    summary = Invite.model_validate(invite).model_dump()
    return CreatedInvite(**summary, token=token, emailed=emailed)


@router.delete("/invites/{invite_id}", status_code=204)
def cancel_invite(invite_id: UUID, user: OwnerUser, db: Db) -> None:
    deleted = db.scalar(
        delete(TeamInvite)
        .where(TeamInvite.id == invite_id, TeamInvite.company_id == user.company_id)
        .returning(TeamInvite.id)
    )
    if not deleted:
        raise HTTPException(404, "Invite not found")
    db.commit()


# The token travels in the body, so that it doesn't end up in server logs.
@router.post("/join/preview")
def preview_invite(body: InviteToken, db: Db) -> InvitePreview:
    invite = _get_invite(db, body.token)
    return InvitePreview(company_name=invite.company.name, email=invite.email, role=invite.role)


@router.post("/join", status_code=201)
def join(body: Join, db: Db, response: Response) -> Me:
    invite = _get_invite(db, body.token)
    let_go_of_unconfirmed(db, invite.email)
    user = User(
        company_id=invite.company_id,
        name=body.name,
        email=invite.email,
        password_hash=hash_password(body.password),
        role=invite.role,
        # The link went to this address, and an owner who can see it too vouches for the person.
        email_confirmed_at=datetime.now(UTC),
    )
    db.add(user)
    db.delete(invite)
    try:
        db.flush()
    except IntegrityError as exc:
        raise HTTPException(409, "This email already has an account. Log in instead.") from exc
    start_session(db, response, user)
    db.commit()
    return Me.model_validate(user)


def _get_member(db: Db, user: User, member_id: UUID) -> User:
    member = db.scalar(select(User).where(User.id == member_id, User.company_id == user.company_id))
    if not member:
        raise HTTPException(404, "Person not found")
    return member


def _keep_an_owner(db: Db, member: User) -> None:
    """Every company needs someone who can manage it."""
    # Locked, so that two owners removing each other at the same moment can't both succeed.
    db.execute(select(Company.id).where(Company.id == member.company_id).with_for_update())
    others = db.scalar(
        select(func.count())
        .select_from(User)
        .where(User.company_id == member.company_id, User.role == Role.owner, User.id != member.id)
    )
    if not others:
        raise HTTPException(409, "A company needs at least one owner")


def _get_invite(db: Db, token: str) -> TeamInvite:
    # Locked, so that one link can't create two accounts.
    invite = db.scalar(
        select(TeamInvite)
        .where(
            TeamInvite.token_hash == hash_token(token), TeamInvite.expires_at > datetime.now(UTC)
        )
        .with_for_update()
    )
    if not invite:
        raise HTTPException(404, "This invite link has expired or was already used")
    return invite
