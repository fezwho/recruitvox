import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from conftest import browser
from livekit import api
from sqlalchemy import select, update
from test_candidates import add_candidate
from test_jobs import JOB

from app import interview_link, plan, rooms
from app.config import settings
from app.interviewer import SpokenTurn
from app.models import Interview

SECRET = "test-secret-that-is-long-enough-to-sign-with"
INTERVIEWER = {"Authorization": "Bearer interviewer-key"}
SHARED = {"text": "What failed, and what did you do?", "good_answer": "SECRET NOTE one"}
PERSONAL = {"text": "Why six services?", "good_answer": "SECRET NOTE two"}
START = {"consent": True}


@pytest.fixture(autouse=True)
def livekit_settings(monkeypatch):
    monkeypatch.setattr(settings, "livekit_url", "wss://example.livekit.cloud")
    monkeypatch.setattr(settings, "livekit_api_key", "test-key")
    monkeypatch.setattr(settings, "livekit_api_secret", SECRET)
    monkeypatch.setattr(settings, "interviewer_key", "interviewer-key")
    monkeypatch.setattr(settings, "max_interview_seconds", 3600)
    monkeypatch.setattr(settings, "agent_deployment", "local")


@pytest.fixture
def job(owner):
    return f"/api/jobs/{owner.post('/api/jobs', json=JOB).json()['id']}"


@pytest.fixture
def candidate(owner, job):
    """Ready for an interview."""
    created = add_candidate(owner, job.rpartition("/")[2])
    url = f"/api/candidates/{created.json()['id']}"
    for target, question in ((job, SHARED), (url, PERSONAL)):
        body = {"questions": [question], "approved": True}
        assert owner.put(f"{target}/questions", json=body).status_code == 200
    return url


@pytest.fixture
def link(owner, candidate):
    return create_link(owner, candidate)


def create_link(client, candidate):
    """What the candidate sends along: the secret part of their link."""
    response = client.post(f"{candidate}/interview", json={"days": 7})
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


def start(link):
    response = browser().post("/api/interview/start", headers=link, json=START)
    assert response.status_code == 201, response.text
    token = response.json()["participant_token"]
    return api.TokenVerifier("test-key", SECRET).verify(token)


def interview_id(claims):
    [agent] = claims.room_config.agents
    return json.loads(agent.metadata)["interview_id"]


def hand_in(claims, *turns):
    body = {"turns": [{"speaker": s, "text": t, "at": now()} for s, t in turns]}
    url = f"/api/interviewer/{interview_id(claims)}/transcript"
    assert browser().post(url, headers=INTERVIEWER, json=body).status_code == 204


def now():
    return datetime.now(UTC).isoformat()


def state(client, candidate):
    return client.get(candidate).json()["interview"]["state"]


def record(link, *pieces):
    client = browser()
    created = client.post(
        "/api/interview/recordings", headers=link, json={"media_type": "video/webm"}
    )
    assert created.status_code == 201, created.text
    url, offset = f"/api/interview/recordings/{created.json()['id']}", 0
    for piece in pieces:
        assert send(link, url, offset, piece).json() == {"size": offset + len(piece)}
        offset += len(piece)
    return url


def send(link, url, offset, piece):
    headers = link | {"Content-Type": "application/octet-stream"}
    return browser().post(f"{url}?offset={offset}", headers=headers, content=piece)


# The link


def test_no_link_before_every_question_is_approved(owner, job, candidate):
    draft = {"questions": [SHARED], "approved": False}
    for target in (job, candidate):
        owner.put(f"{target}/questions", json=draft)
        refused = owner.post(f"{candidate}/interview", json={"days": 7})
        assert refused.status_code == 409
        assert "Approve" in refused.json()["detail"]
        owner.put(f"{target}/questions", json=draft | {"approved": True})
    assert create_link(owner, candidate)


def test_a_viewer_cannot_create_or_delete_a_link(viewer, candidate, link):
    assert viewer.post(f"{candidate}/interview", json={"days": 7}).status_code == 403
    assert viewer.delete(f"{candidate}/interview").status_code == 403
    assert viewer.get(f"{candidate}/interview").status_code == 200


def test_the_link_shows_the_candidate_only_what_they_may_know(link):
    response = browser().get("/api/interview", headers=link)
    assert response.json() == {
        "company": "Harbor",
        "role": "Backend Developer",
        "candidate": "Alex Morgan",
        "minutes": 20,
        "state": "invited",
    }


def test_wrong_replaced_and_expired_links_are_refused(owner, candidate, link, db):
    wrong = {"Authorization": "Bearer nonsense"}
    assert browser().get("/api/interview", headers=wrong).status_code == 404
    new = create_link(owner, candidate)
    assert browser().get("/api/interview", headers=link).status_code == 404
    assert browser().get("/api/interview", headers=new).status_code == 200

    db.execute(update(Interview).values(expires_at=datetime.now(UTC) - timedelta(minutes=1)))
    db.commit()
    assert browser().get("/api/interview", headers=new).status_code == 404
    assert browser().post("/api/interview/start", headers=new, json=START).status_code == 404
    assert state(owner, candidate) == "expired"


# Joining


@pytest.mark.parametrize("body", [{}, {"consent": False}, START | {"room": "another"}])
def test_nobody_joins_without_agreeing_to_be_recorded(link, body):
    assert browser().post("/api/interview/start", headers=link, json=body).status_code == 422


def test_the_pass_opens_one_room_and_brings_our_interviewer(owner, candidate, link):
    claims = start(link)
    assert claims.video.room_join
    assert claims.video.room.startswith(f"interview-{interview_id(claims)}-")
    assert set(claims.video.can_publish_sources) == {"camera", "microphone"}
    assert not (claims.video.room_admin or claims.video.room_create or claims.video.room_record)
    [agent] = claims.room_config.agents
    assert (agent.agent_name, agent.deployment) == ("recruitvox-interviewer", "local")
    assert claims.room_config.departure_timeout > 60  # as long as the interviewer waits
    # The candidate can read their pass, so it holds an ID and nothing about the questions.
    assert set(json.loads(agent.metadata)) == {"interview_id"}
    assert state(owner, candidate) == "live"


def test_joining_again_returns_to_the_same_call(link):
    first, second = start(link), start(link)
    assert first.video.room == second.video.room
    assert first.identity == second.identity


def test_a_room_without_an_interviewer_is_replaced(link, db, monkeypatch):
    checked = []
    monkeypatch.setattr(rooms, "close_if_abandoned", lambda room: checked.append(room) or True)
    room = start(link).video.room
    start(link)
    assert checked == []  # the interviewer may still be on its way
    long_ago = datetime.now(UTC) - timedelta(minutes=2)
    db.execute(update(Interview).values(started_at=long_ago))
    db.commit()
    assert start(link).video.room != room
    assert len(checked) == 1
    assert db.scalar(select(Interview.started_at)) > long_ago  # a new call, with all its time


def test_coming_back_to_a_waiting_interviewer_keeps_the_clock(link, db, monkeypatch):
    monkeypatch.setattr(rooms, "close_if_abandoned", lambda _: False)
    start(link)
    earlier = datetime.now(UTC) - timedelta(minutes=2)
    db.execute(update(Interview).values(started_at=earlier))
    db.commit()
    start(link)
    assert db.scalar(select(Interview.started_at)) == earlier


def test_an_unreachable_livekit_does_not_block_joining(monkeypatch):
    monkeypatch.setattr(settings, "livekit_url", "http://127.0.0.1:9")
    assert rooms.close_if_abandoned("interview-1") is False


def test_a_link_cannot_be_started_forever(link, db):
    db.execute(update(Interview).values(starts=10))
    db.commit()
    assert browser().post("/api/interview/start", headers=link, json=START).status_code == 409


def test_a_link_cannot_be_replaced_during_the_call(owner, candidate, link):
    start(link)
    assert owner.post(f"{candidate}/interview", json={"days": 7}).status_code == 409
    assert owner.delete(f"{candidate}/interview").status_code == 409


def test_an_interview_that_never_ended_can_be_started_again(owner, candidate, link, db):
    start(link)
    db.execute(update(Interview).values(started_at=datetime.now(UTC) - timedelta(minutes=26)))
    db.commit()
    assert state(owner, candidate) == "interrupted"
    start(link)
    assert state(owner, candidate) == "live"


def test_missing_livekit_keys_give_a_clear_error(link, monkeypatch):
    monkeypatch.setattr(settings, "livekit_url", "")
    response = browser().post("/api/interview/start", headers=link, json=START)
    assert response.status_code == 503
    assert response.json() == {"detail": "LiveKit is not configured"}


# The interviewer


def test_the_interviewer_gets_the_brief_as_it_was_approved(owner, job, candidate, link):
    # Changes after the link was made need a new link.
    new = {"questions": [SHARED | {"text": "Not approved"}], "approved": False}
    owner.put(f"{job}/questions", json=new)
    owner.put(job, json=JOB | {"title": "Changed"})
    response = browser().get(f"/api/interviewer/{interview_id(start(link))}", headers=INTERVIEWER)
    assert response.json()["seconds"] == 1200
    assert response.json()["brief"] == {
        "company": "Harbor",
        "role": "Backend Developer",
        "level": "mid",
        "job_description": "Own the order service.",
        "looking_for": ["Designs reliable services (must have)", "Knows PostgreSQL (nice to have)"],
        "questions": [SHARED["text"], PERSONAL["text"]],
        "candidate": "Alex Morgan",
        "cv": "Alex Morgan, backend developer. Moved one large application to six services.",
    }
    assert "SECRET NOTE" not in response.text


def test_the_length_can_be_capped_to_save_credits(link, monkeypatch):
    monkeypatch.setattr(settings, "max_interview_seconds", 240)
    assert browser().get("/api/interview", headers=link).json()["minutes"] == 4
    url = f"/api/interviewer/{interview_id(start(link))}"
    assert browser().get(url, headers=INTERVIEWER).json()["seconds"] == 240


def test_a_short_interview_still_reaches_the_candidates_own_questions(
    owner, job, candidate, monkeypatch
):
    def questions(*texts):
        body = [{"text": text, "good_answer": ""} for text in texts]
        return {"questions": body, "approved": True}

    monkeypatch.setattr(settings, "max_interview_seconds", 240)
    owner.put(f"{job}/questions", json=questions("job 1", "job 2", "job 3", "job 4"))
    owner.put(f"{candidate}/questions", json=questions("own 1", "own 2"))
    order = ["job 1", "own 1", "job 2", "own 2", "job 3", "job 4"]

    # The company sees the same order as the interviewer gets, and how far it will come.
    shown = owner.get(candidate).json()["plan"]
    assert [question["text"] for question in shown["questions"]] == order
    assert (shown["minutes"], shown["fits"]) == (4, 3)
    url = f"/api/interviewer/{interview_id(start(create_link(owner, candidate)))}"
    assert browser().get(url, headers=INTERVIEWER).json()["brief"]["questions"] == order


def test_the_plan_uses_the_pace_of_the_interviewer():
    clock = Path("../agent/src/clock.py").read_text()
    assert f"\nWRAP_UP_SECONDS = {plan.WRAP_UP_SECONDS}\n" in clock
    assert f"\nMIN_QUESTION_SECONDS = {plan.MIN_QUESTION_SECONDS}\n" in clock


def test_only_the_interviewer_gets_in(owner, link, monkeypatch):
    joined = browser().post("/api/interview/start", headers=link, json=START).json()
    claims = api.TokenVerifier("test-key", SECRET).verify(joined["participant_token"])
    url = f"/api/interviewer/{interview_id(claims)}"
    # A candidate's pass is signed with the same LiveKit secret, and still must not work.
    a_pass = {"Authorization": f"Bearer {joined['participant_token']}"}
    for client, headers in ((owner, {}), (browser(), link), (browser(), a_pass)):
        assert client.get(url, headers=headers).status_code == 401
        assert client.post(f"{url}/transcript", headers=headers, json={}).status_code == 401
    # When nobody set a key, no key works, and no call starts that would get no interviewer.
    monkeypatch.setattr(settings, "interviewer_key", "")
    for headers in (INTERVIEWER, {"Authorization": "Bearer "}):
        assert browser().get(url, headers=headers).status_code == 401
    assert browser().post("/api/interview/start", headers=link, json=START).status_code == 503


# The result


def test_the_transcript_finishes_the_interview_for_good(owner, candidate, link):
    claims = start(link)
    turns = [("interviewer", "Hello, are you ready?"), ("candidate", "Yes.")]
    hand_in(claims, *turns)
    hand_in(claims, ("candidate", "Something else"))
    saved = owner.get(f"{candidate}/interview").json()
    assert saved["state"] == "finished"
    assert [(turn["speaker"], turn["text"]) for turn in saved["transcript"]] == turns
    assert SpokenTurn(**saved["transcript"][0]).at <= datetime.now(UTC)

    assert browser().get("/api/interview", headers=link).json()["state"] == "finished"
    assert browser().post("/api/interview/start", headers=link, json=START).status_code == 409
    assert owner.post(f"{candidate}/interview", json={"days": 7}).status_code == 409


def test_a_call_in_which_the_candidate_said_nothing_does_not_count(owner, candidate, link):
    hand_in(start(link), ("interviewer", "I can't hear you."))
    assert state(owner, candidate) == "invited"
    start(link)


def test_the_recording_is_saved_in_pieces_and_can_be_watched(owner, candidate, link, files):
    claims = start(link)
    url = record(link, b"first ", b"second ")
    # The answer to a piece got lost, so the browser sends it again.
    assert send(link, url, 6, b"second ").json() == {"size": 13}
    assert send(link, url, 99, b"later").status_code == 409
    hand_in(claims, ("candidate", "Yes."))
    assert send(link, url, 13, b"last").json() == {"size": 17}  # still uploading after the call

    [recording] = owner.get(f"{candidate}/interview").json()["recordings"]
    video = f"{candidate}/interview/recordings/{recording['id']}"
    watched = owner.get(video)
    assert watched.content == b"first second last"
    assert watched.headers["content-type"] == "video/webm"
    part = owner.get(video, headers={"Range": "bytes=6-11"})
    assert (part.status_code, part.content) == (206, b"second")


def moment(link, **change):
    body = {"id": str(uuid4()), "kind": "looked_away", "seconds_ago": 12.5, "seconds": 8} | change
    return browser().post("/api/interview/moments", headers=link, json=body)


def test_moments_are_saved_for_a_person_to_check(owner, candidate, link):
    claims = start(link)
    assert owner.get(f"{candidate}/interview").json()["watched"] is False
    assert browser().post("/api/interview/watched", headers=link).status_code == 204
    again = str(uuid4())
    before = datetime.now(UTC)
    for _ in range(2):  # the first answer got lost, so the browser sends it again
        assert moment(link, id=again).status_code == 204
    hand_in(claims, ("candidate", "Yes."))
    # The last one ended together with the call.
    assert moment(link, kind="left_page", seconds_ago=60, seconds=3).status_code == 204

    interview = owner.get(f"{candidate}/interview").json()
    assert interview["watched"] is True
    assert [(m["kind"], m["seconds"]) for m in interview["moments"]] == [
        ("left_page", 3),
        ("looked_away", 8),
    ]
    at = datetime.fromisoformat(interview["moments"][1]["at"])
    assert abs(before - timedelta(seconds=12.5) - at) < timedelta(seconds=5)


def test_moments_are_limited(link, monkeypatch):
    assert moment(link).status_code == 409  # not started
    start(link)
    # Only what we told the candidate about. Nothing about feelings can ever be stored.
    assert moment(link, kind="nervous").status_code == 422
    assert moment(link, seconds=-1).status_code == 422
    assert browser().post("/api/interview/moments", json={}).status_code == 401
    monkeypatch.setattr(interview_link, "MAX_MOMENTS", 1)
    assert [moment(link).status_code for _ in range(2)] == [204, 409]


def test_recording_is_limited(link, monkeypatch, db):
    new = {"media_type": "video/webm"}
    recordings = "/api/interview/recordings"
    assert browser().post(recordings, headers=link, json=new).status_code == 409  # not started
    claims = start(link)
    page = {"media_type": "text/html"}
    assert browser().post(recordings, headers=link, json=page).status_code == 422
    url = record(link, b"video")
    monkeypatch.setattr("app.interview_link.MAX_RECORDING_BYTES", 8)
    assert send(link, url, 5, b"more").status_code == 413
    hand_in(claims, ("candidate", "Yes."))
    db.execute(update(Interview).values(finished_at=datetime.now(UTC) - timedelta(hours=2)))
    db.commit()
    assert send(link, url, 5, b"x").status_code == 409


def test_one_link_cannot_write_to_another_interview(owner, job, candidate, link):
    start(link)
    url = record(link, b"video")
    other = add_candidate(owner, job.rpartition("/")[2], email="b@mail.com").json()["id"]
    body = {"questions": [PERSONAL], "approved": True}
    owner.put(f"/api/candidates/{other}/questions", json=body)
    other_link = create_link(owner, f"/api/candidates/{other}")
    start(other_link)
    assert send(other_link, url, 5, b"evil").status_code == 404
    recording = url.rpartition("/")[2]
    watched = owner.get(f"/api/candidates/{other}/interview/recordings/{recording}")
    assert watched.status_code == 404


@pytest.mark.parametrize("target", ["interview", "candidate", "job"])
def test_deleting_removes_the_recording_file(owner, job, candidate, link, files, target):
    claims = start(link)
    record(link, b"video")
    hand_in(claims, ("candidate", "Yes."))
    assert len(files()) == 2
    url = {"interview": f"{candidate}/interview", "candidate": candidate, "job": job}[target]
    assert owner.delete(url).status_code == 204
    assert len(files()) == (1 if target == "interview" else 0)
    assert browser().get("/api/interview", headers=link).status_code == 404
