from datetime import UTC, datetime, timedelta

import pytest
from conftest import PASSWORD, add_teammate, browser
from sqlalchemy import select, update

from app.models import TeamInvite
from app.security import hash_token


def invite(client, email="new@harbor.com", role="recruiter"):
    return client.post("/api/invites", json={"email": email, "role": role})


def join(token, **extra):
    body = {"token": token, "name": "New", "password": PASSWORD} | extra
    return browser().post("/api/join", json=body)


def member_id(client, role):
    return next(m["id"] for m in client.get("/api/team").json() if m["role"] == role)


def test_invited_person_joins_the_company_with_the_chosen_role(owner):
    token = invite(owner).json()["token"]
    preview = browser().post("/api/join/preview", json={"token": token}).json()
    assert preview == {"company_name": "Harbor", "email": "new@harbor.com", "role": "recruiter"}
    me = join(token).json()
    assert (me["email"], me["role"]) == ("new@harbor.com", "recruiter")
    assert me["company"] == {"name": "Harbor"}


def test_invite_link_works_once(owner):
    token = invite(owner).json()["token"]
    assert join(token).status_code == 201
    assert join(token).status_code == 404


def test_invited_person_cannot_change_their_role_or_email(owner):
    token = invite(owner, role="viewer").json()["token"]
    assert join(token, role="owner").status_code == 422
    assert join(token, email="else@harbor.com").status_code == 422


def test_expired_cancelled_replaced_and_made_up_links_are_refused(owner, db):
    first = invite(owner).json()["token"]
    second = invite(owner).json()
    assert join(first).status_code == 404  # replaced by the second
    assert owner.delete(f"/api/invites/{second['id']}").status_code == 204
    assert join(second["token"]).status_code == 404
    third = invite(owner).json()["token"]
    db.execute(update(TeamInvite).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
    db.commit()
    assert join(third).status_code == 404
    assert join("made-up").status_code == 404


def test_invite_token_is_shown_once_and_stored_as_a_hash(owner, db):
    token = invite(owner).json()["token"]
    assert db.scalar(select(TeamInvite.token_hash)) == hash_token(token)
    assert "token" not in owner.get("/api/invites").json()[0]


@pytest.mark.parametrize("role", ["recruiter", "viewer"])
def test_only_owners_manage_the_team(role, request, owner):
    client = request.getfixturevalue(role)
    someone = member_id(owner, "owner")
    assert client.get("/api/team").status_code == 200
    assert client.get("/api/invites").status_code == 403
    assert invite(client).status_code == 403
    assert client.patch(f"/api/team/{someone}", json={"role": "viewer"}).status_code == 403
    assert client.delete(f"/api/team/{someone}").status_code == 403


def test_role_change_applies_immediately(owner, recruiter):
    assert owner.patch(
        f"/api/team/{member_id(owner, 'recruiter')}", json={"role": "viewer"}
    ).is_success
    assert recruiter.get("/api/me").json()["role"] == "viewer"


def test_removed_person_is_logged_out(owner, recruiter):
    assert owner.delete(f"/api/team/{member_id(owner, 'recruiter')}").status_code == 204
    assert recruiter.get("/api/me").status_code == 401


def test_company_always_keeps_an_owner(owner):
    me = owner.get("/api/me").json()["id"]
    assert owner.patch(f"/api/team/{me}", json={"role": "viewer"}).status_code == 409
    assert owner.delete(f"/api/team/{me}").status_code == 409
    add_teammate(owner, "owner", "second@harbor.com")
    assert owner.patch(f"/api/team/{me}", json={"role": "viewer"}).status_code == 200


def test_cannot_invite_someone_who_has_an_account(owner, stranger):
    assert invite(owner, "owner@rival.com").status_code == 409
