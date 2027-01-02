from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from conftest import browser
from fastapi import HTTPException
from sqlalchemy import func, select, update
from test_candidates import add_candidate
from test_interviews import candidate, create_link, job, livekit_settings  # noqa: F401
from test_team import invite

from app import limits
from app.model import OutOfCredits
from app.models import Attempt


@pytest.fixture(autouse=True)
def small(monkeypatch):
    """Two instead of fifty."""
    for name in ("DRAFTS", "CVS", "EMAILS", "SIGN_UPS", "SIGN_UPS_FROM"):
        monkeypatch.setattr(limits, name, getattr(limits, name)._replace(most=2))


def test_each_company_has_its_own_limit_which_ends_after_a_day(owner, recruiter, stranger, db):
    # Inviting the recruiter was the first.
    assert invite(owner, "a@harbor.com").status_code == 201
    refused = invite(owner, "b@harbor.com")
    assert refused.status_code == 429
    assert "50 emails today" in refused.json()["detail"]
    assert invite(stranger, "b@rival.com").status_code == 201
    db.execute(update(Attempt).values(created_at=datetime.now(UTC) - timedelta(hours=25)))
    db.commit()
    assert invite(owner, "b@harbor.com").status_code == 201


def test_refused_invites_do_not_count(owner, stranger):
    for _ in range(3):
        assert invite(owner, "owner@rival.com").status_code == 409
    assert invite(owner).status_code == 201


def test_interview_links_count_as_emails(owner, candidate):  # noqa: F811
    create_link(owner, candidate)
    create_link(owner, candidate)
    assert owner.post(f"{candidate}/interview", json={"days": 7}).status_code == 429


def test_cvs_are_limited(owner, job):  # noqa: F811
    answers = [
        add_candidate(owner, job.rpartition("/")[2], email=f"{n}@mail.com").status_code
        for n in range(3)
    ]
    assert answers == [201, 201, 429]


def test_drafts_are_limited_even_when_the_model_fails(owner, job, monkeypatch):  # noqa: F811
    def no_credits(*_):
        raise OutOfCredits("none left")

    monkeypatch.setattr("app.questions.draft_plan", no_credits)
    url = f"{job}/plan/draft"
    assert [owner.post(url).status_code for _ in range(3)] == [503, 503, 429]


def sign_up(email):
    body = {"company_name": "A", "name": "A", "email": email, "password": "correct horse battery"}
    return browser().post("/api/signup", json=body).status_code


def test_sign_ups_are_limited(db):
    assert [sign_up(f"{n}@mail.com") for n in range(3)] == [201, 201, 429]


def test_looking_for_accounts_through_sign_up_is_limited(owner, db):
    assert [sign_up("owner@harbor.com") for _ in range(2)] == [409, 429]


def test_old_attempts_are_deleted(db):
    limits.use(db, limits.CVS, "a")
    db.execute(update(Attempt).values(created_at=datetime.now(UTC) - timedelta(days=2)))
    limits.use(db, limits.CVS, "b")
    assert db.scalar(select(func.count()).select_from(Attempt)) == 1


def test_the_same_key_is_counted_per_action(db):
    for limit in (limits.CVS, limits.DRAFTS):
        limits.use(db, limit, "a")
        limits.use(db, limit, "a")
        with pytest.raises(HTTPException):
            limits.use(db, limit, "a")


@pytest.mark.parametrize(
    ("host", "counted_as"),
    [
        ("203.0.113.9", "203.0.113.9"),
        ("2001:db8:1:2:aaaa::1", "2001:db8:1:2::/64"),
        ("testclient", "testclient"),
    ],
)
def test_addresses(host, counted_as):
    assert limits.address(SimpleNamespace(client=SimpleNamespace(host=host))) == counted_as
