from datetime import UTC, datetime, timedelta

import pytest
from conftest import PASSWORD, browser, sign_up
from sqlalchemy import select, update

from app.models import FailedLogin, LoginSession, User
from app.security import SESSION_COOKIE, hash_token


def log_in(client, email="owner@harbor.com", password=PASSWORD):
    return client.post("/api/login", json={"email": email, "password": password})


def test_sign_up_creates_a_company_with_its_owner_and_logs_in(owner):
    me = owner.get("/api/me").json()
    assert me["role"] == "owner"
    assert me["company"] == {"name": "Harbor"}
    assert "password_hash" not in me


def test_password_and_session_are_stored_only_as_hashes(owner, db):
    assert db.scalar(select(User.password_hash)).startswith("$argon2id$")
    token = owner.cookies[SESSION_COOKIE]
    assert db.scalar(select(LoginSession.token_hash)) == hash_token(token) != token


def test_session_cookie_is_protected(db):
    client = browser()
    response = client.post(
        "/api/signup",
        json={"company_name": "A", "name": "A", "email": "a@a.com", "password": PASSWORD},
    )
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith("__host-session=")
    for flag in ("httponly", "secure", "samesite=lax", "path=/"):
        assert flag in cookie
    assert "domain" not in cookie


@pytest.mark.parametrize(
    "change",
    [
        {"password": "too short"},
        {"email": "not-an-email"},
        {"name": "   "},
        {"role": "owner"},
        {"company_id": "00000000-0000-0000-0000-000000000000"},
    ],
)
def test_sign_up_refuses_bad_or_unexpected_fields(db, change):
    body = {"company_name": "A", "name": "A", "email": "a@a.com", "password": PASSWORD}
    assert browser().post("/api/signup", json=body | change).status_code == 422


def test_one_account_per_email_whatever_the_capitals(owner):
    body = {"company_name": "X", "name": "X", "email": "OWNER@Harbor.com", "password": PASSWORD}
    assert browser().post("/api/signup", json=body).status_code == 409
    assert log_in(browser(), "Owner@HARBOR.com").status_code == 200


def test_wrong_password_and_unknown_email_look_the_same(owner):
    wrong = log_in(browser(), password="wrong password 123")
    unknown = log_in(browser(), email="nobody@harbor.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_guessing_passwords_is_stopped_then_allowed_again(owner, db):
    client = browser()
    for _ in range(10):
        assert log_in(client, password="wrong password 123").status_code == 401
    assert log_in(client).status_code == 429  # even the right password
    db.execute(update(FailedLogin).values(created_at=datetime.now(UTC) - timedelta(minutes=16)))
    db.commit()
    assert log_in(client).status_code == 200


def test_log_out_ends_the_session_on_the_server(owner):
    stolen = {"cookie": f"{SESSION_COOKIE}={owner.cookies[SESSION_COOKIE]}"}
    assert browser().get("/api/me", headers=stolen).status_code == 200
    assert owner.post("/api/logout").status_code == 204
    assert owner.get("/api/me").status_code == 401
    assert browser().get("/api/me", headers=stolen).status_code == 401


def test_expired_session_is_refused(owner, db):
    db.execute(update(LoginSession).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
    db.commit()
    assert owner.get("/api/me").status_code == 401


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({"sec-fetch-site": "cross-site"}, 403),
        ({"sec-fetch-site": "same-site"}, 403),
        ({"origin": "https://evil.example"}, 403),
        ({"origin": "null"}, 403),
        ({"sec-fetch-site": "same-origin"}, 204),
        ({"origin": "https://testserver"}, 204),
    ],
)
def test_other_websites_cannot_act_for_a_logged_in_person(owner, headers, status):
    assert owner.post("/api/logout", headers=headers).status_code == status


def test_sign_ups_are_separate_companies(owner, db):
    other = sign_up("Harbor", "other@harbor.com")  # the same company name on purpose
    assert [m["email"] for m in other.get("/api/team").json()] == ["other@harbor.com"]
