"""One company must never see or change another company's data."""

import re

import pytest
from conftest import PASSWORD, browser
from test_candidates import add_candidate
from test_jobs import JOB

from app.main import app

# Open on purpose. Every other address must need a login, including ones added later.
PUBLIC = {
    "/api/health",
    "/api/health/ready",
    "/api/signup",
    "/api/login",
    "/api/logout",
    "/api/join",
    "/api/join/preview",
    "/api/password/forgot",
    "/api/password/reset",
    "/api/password/reset/preview",
}
ID = "00000000-0000-0000-0000-000000000000"

PRIVATE = [
    (method, path)
    for path, operations in app.openapi()["paths"].items()
    if path not in PUBLIC
    for method in operations
]


# For people who still have to confirm their email.
UNCONFIRMED = {"/api/me", "/api/confirm", "/api/confirm/send"}


def test_the_list_of_private_addresses_is_not_empty():
    assert len(PRIVATE) >= 28


@pytest.mark.parametrize(("method", "path"), PRIVATE)
def test_every_private_address_needs_a_login(db, method, path):
    url = re.sub(r"{\w+}", ID, path)
    if (method, path) == ("post", "/api/jobs/{job_id}/candidates"):
        # The form is read before the login is checked, so it has to be complete.
        assert add_candidate(browser(), ID).status_code == 401
        return
    assert browser().request(method, url).status_code == 401


@pytest.mark.parametrize(
    ("method", "path"),
    # Candidates and the interviewer have keys of their own, and no account.
    [
        (method, path)
        for method, path in PRIVATE
        if path not in UNCONFIRMED and not path.startswith("/api/interview")
    ],
)
def test_every_private_address_needs_a_confirmed_email(db, method, path):
    client = browser()
    body = {"company_name": "A", "name": "A", "email": "a@a.com", "password": PASSWORD}
    assert client.post("/api/signup", json=body).status_code == 201
    url = re.sub(r"{\w+}", ID, path)
    if (method, path) == ("post", "/api/jobs/{job_id}/candidates"):
        assert add_candidate(client, ID).status_code == 403
        return
    assert client.request(method, url).status_code == 403


def test_another_company_cannot_find_change_or_delete_a_job(owner, stranger):
    url = f"/api/jobs/{owner.post('/api/jobs', json=JOB).json()['id']}"
    assert stranger.get("/api/jobs").json() == []
    assert stranger.get(url).status_code == 404
    assert stranger.put(url, json=JOB | {"title": "Taken"}).status_code == 404
    assert stranger.delete(url).status_code == 404
    assert owner.get(url).json()["title"] == JOB["title"]


def test_another_company_cannot_see_or_change_the_team(owner, stranger):
    [me] = owner.get("/api/team").json()
    assert me["email"] not in stranger.get("/api/team").text
    assert stranger.patch(f"/api/team/{me['id']}", json={"role": "viewer"}).status_code == 404
    assert stranger.delete(f"/api/team/{me['id']}").status_code == 404


def test_another_company_cannot_see_or_cancel_invites(owner, stranger):
    invite = owner.post("/api/invites", json={"email": "n@harbor.com", "role": "viewer"}).json()
    assert stranger.get("/api/invites").json() == []
    assert stranger.delete(f"/api/invites/{invite['id']}").status_code == 404
    assert len(owner.get("/api/invites").json()) == 1


def test_another_company_cannot_reach_a_candidate(owner, stranger, files):
    job_url = f"/api/jobs/{owner.post('/api/jobs', json=JOB).json()['id']}"
    url = f"/api/candidates/{add_candidate(owner, job_url.rpartition('/')[2]).json()['id']}"
    questions = {"questions": [], "approved": False}

    assert stranger.get(f"{job_url}/candidates").status_code == 404
    assert add_candidate(stranger, job_url.rpartition("/")[2]).status_code == 404
    plan = questions | {"parts": owner.get(job_url).json()["parts"]}
    assert stranger.put(f"{job_url}/plan", json=plan).status_code == 404
    assert stranger.post(f"{job_url}/plan/draft").status_code == 404
    assert stranger.get(url).status_code == 404
    assert stranger.get(f"{url}/cv").status_code == 404
    assert stranger.put(f"{url}/questions", json=questions).status_code == 404
    assert stranger.post(f"{url}/questions/draft").status_code == 404
    assert stranger.post(f"{url}/interview", json={"days": 7}).status_code == 404
    assert stranger.get(f"{url}/interview").status_code == 404
    assert stranger.get(f"{url}/interview/recordings/{ID}").status_code == 404
    assert stranger.delete(f"{url}/interview").status_code == 404
    assert stranger.delete(url).status_code == 404
    assert owner.get(url).status_code == 200
    assert len(files()) == 1
