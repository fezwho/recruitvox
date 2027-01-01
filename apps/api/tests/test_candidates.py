import pytest
from cv_files import TEXT, docx, pdf
from test_jobs import JOB, save_plan


def add_candidate(client, job_id, name="Alex Morgan", email="Alex@mail.com", cv=None):
    return client.post(
        f"/api/jobs/{job_id}/candidates",
        data={"name": name, "email": email},
        files={"cv": ("../../evil.exe", pdf() if cv is None else cv)},
    )


@pytest.fixture
def job(owner):
    return owner.post("/api/jobs", json=JOB).json()


@pytest.fixture
def candidate(owner, job):
    response = add_candidate(owner, job["id"])
    assert response.status_code == 201, response.text
    return response.json()


def test_a_cv_is_read_and_kept(owner, job, candidate, files):
    assert candidate["email"] == "alex@mail.com"
    assert candidate["cv_text"] == TEXT
    assert not candidate["ready"]
    [listed] = owner.get(f"/api/jobs/{job['id']}/candidates").json()
    assert listed["id"] == candidate["id"]
    assert "cv_text" not in listed

    [file] = files()
    assert file.name == f"{candidate['id']}.pdf"  # never the name the visitor chose
    download = owner.get(f"/api/candidates/{candidate['id']}/cv")
    assert download.content == pdf()
    assert download.headers["content-type"] == "application/pdf"
    assert download.headers["x-content-type-options"] == "nosniff"
    disposition = download.headers["content-disposition"]
    assert disposition == "attachment; filename*=UTF-8''Alex%20Morgan%20CV.pdf"


def test_any_name_is_safe_in_the_download(owner, job):
    created = add_candidate(owner, job["id"], name='Zoë "/../ 李', cv=docx()).json()
    download = owner.get(f"/api/candidates/{created['id']}/cv")
    assert download.headers["content-disposition"].isascii()
    assert "/" not in download.headers["content-disposition"]


def test_the_same_person_cannot_be_added_twice(owner, job, candidate, files):
    again = add_candidate(owner, job["id"], email="ALEX@mail.com")
    assert again.status_code == 409
    assert len(files()) == 1
    other_job = owner.post("/api/jobs", json=JOB).json()
    assert add_candidate(owner, other_job["id"]).status_code == 201


def test_an_unusable_file_leaves_nothing_behind(owner, job, files):
    refused = add_candidate(owner, job["id"], cv=b"not a cv")
    assert refused.status_code == 422
    assert "PDF or a Word" in refused.json()["detail"]
    assert add_candidate(owner, job["id"], email="nobody").status_code == 422
    assert owner.get(f"/api/jobs/{job['id']}/candidates").json() == []
    assert files() == []


def test_deleting_removes_the_file_too(owner, job, candidate, files):
    assert owner.delete(f"/api/candidates/{candidate['id']}").status_code == 204
    assert files() == []
    created = add_candidate(owner, job["id"]).json()
    assert len(files()) == 1
    assert owner.delete(f"/api/jobs/{job['id']}").status_code == 204
    assert files() == []
    assert owner.get(f"/api/candidates/{created['id']}").status_code == 404


def test_viewers_can_only_read(viewer, job, candidate):
    url = f"/api/candidates/{candidate['id']}"
    assert viewer.get(url).status_code == 200
    assert viewer.get(f"{url}/cv").status_code == 200
    assert add_candidate(viewer, job["id"], email="b@mail.com").status_code == 403
    assert viewer.delete(url).status_code == 403
    body = {"questions": [], "approved": False}
    assert viewer.put(f"{url}/questions", json=body).status_code == 403
    assert viewer.post(f"{url}/questions/draft").status_code == 403
    job_url = f"/api/jobs/{job['id']}"
    assert save_plan(viewer, job_url, []).status_code == 403
    assert viewer.post(f"{job_url}/plan/draft").status_code == 403


def test_recruiters_can_add_candidates(recruiter, job):
    assert add_candidate(recruiter, job["id"]).status_code == 201
