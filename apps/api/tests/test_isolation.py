"""One company must never see or change another company's data."""

import pytest
from conftest import browser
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
    "/api/interviews",  # until invite links arrive in Phase 4
}
ID = "00000000-0000-0000-0000-000000000000"

PRIVATE = [
    (method, path)
    for path, operations in app.openapi()["paths"].items()
    if path not in PUBLIC
    for method in operations
]


def test_the_list_of_private_addresses_is_not_empty():
    assert len(PRIVATE) >= 12


@pytest.mark.parametrize(("method", "path"), PRIVATE)
def test_every_private_address_needs_a_login(db, method, path):
    url = path.replace("{job_id}", ID).replace("{member_id}", ID).replace("{invite_id}", ID)
    assert browser().request(method, url).status_code == 401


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
