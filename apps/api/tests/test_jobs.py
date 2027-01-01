import pytest

JOB = {
    "title": "Backend Developer",
    "description": "Own the order service.",
    "level": "mid",
    "interview_minutes": 20,
    "looking_for": [
        {"text": "Designs reliable services", "importance": "must"},
        {"text": "Knows PostgreSQL", "importance": "nice"},
    ],
    "practical": ["expected_salary", "notice_period"],
    "practical_own": ["Can you travel once a month?"],
    "team_values": "We review each other's work every day.",
    "tell_candidates": "The pay is 60,000 to 70,000 euros.",
}


def save_plan(client, url, questions, approved=True, parts=None):
    """`url` of the job. Questions without a part go to the first topic."""
    body = {
        "parts": client.get(url).json()["parts"] if parts is None else parts,
        "questions": [{"part": "topic-1"} | question for question in questions],
        "approved": approved,
    }
    return client.put(f"{url}/plan", json=body)


@pytest.fixture
def job(owner):
    response = owner.post("/api/jobs", json=JOB)
    assert response.status_code == 201, response.text
    return response.json()


def test_posted_job_keeps_everything_in_order(owner, job):
    saved = owner.get(f"/api/jobs/{job['id']}").json()
    assert {key: saved[key] for key in JOB} == JOB
    assert [j["id"] for j in owner.get("/api/jobs").json()] == [job["id"]]


def test_job_can_be_changed_and_deleted(owner, job):
    url = f"/api/jobs/{job['id']}"
    changed = JOB | {"title": "Senior Backend Developer", "level": "senior"}
    assert owner.put(url, json=changed).json()["title"] == "Senior Backend Developer"
    assert owner.get(url).json()["level"] == "senior"
    assert owner.delete(url).status_code == 204
    assert owner.get(url).status_code == 404


@pytest.mark.parametrize(
    "change",
    [
        {"title": "  "},
        {"description": ""},
        {"level": "wizard"},
        {"interview_minutes": 4},
        {"interview_minutes": 61},
        {"looking_for": []},
        {"practical": ["age"]},
        {"practical_own": ["x"] * 4},
        {"team_values": "x" * 3001},
        {"parts": []},
        {"looking_for": [{"text": "x", "importance": "must"}] * 11},
        {"looking_for": [{"text": "x", "importance": "maybe"}]},
        {"company_id": "00000000-0000-0000-0000-000000000000"},
    ],
)
def test_bad_or_unexpected_job_fields_are_refused(owner, change):
    assert owner.post("/api/jobs", json=JOB | change).status_code == 422


def test_recruiters_can_edit_jobs(recruiter):
    created = recruiter.post("/api/jobs", json=JOB)
    assert created.status_code == 201
    assert recruiter.delete(f"/api/jobs/{created.json()['id']}").status_code == 204


def test_viewers_can_only_read(viewer, job):
    url = f"/api/jobs/{job['id']}"
    assert viewer.get(url).status_code == 200
    assert viewer.post("/api/jobs", json=JOB).status_code == 403
    assert viewer.put(url, json=JOB).status_code == 403
    assert viewer.delete(url).status_code == 403
