import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from conftest import browser
from livekit import api
from sqlalchemy import select, update
from test_candidates import add_candidate
from test_jobs import JOB, save_plan

from app import interview_link, rooms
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
    assert save_plan(owner, job, [SHARED]).status_code == 200
    assert save_own(owner, url, [PERSONAL]).status_code == 200
    return url


def save_own(client, url, questions, approved=True):
    body = {
        "questions": [{"part": "topic-1"} | question for question in questions],
        "approved": approved,
    }
    return client.put(f"{url}/questions", json=body)


@pytest.fixture
def link(owner, candidate):
    return create_link(owner, candidate)


def create_link(client, candidate, **options):
    """What the candidate sends along: the secret part of their link."""
    response = client.post(f"{candidate}/interview", json={"days": 7} | options)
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


def hand_in(claims, *turns, **more):
    """Each turn is (speaker, text) or (speaker, text, part)."""
    names = ("speaker", "text", "part")
    body = {"turns": [dict(zip(names, t, strict=False)) | {"at": now()} for t in turns]} | more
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
    for save, target in ((save_plan, job), (save_own, candidate)):
        save(owner, target, [SHARED], approved=False)
        refused = owner.post(f"{candidate}/interview", json={"days": 7})
        assert refused.status_code == 409
        assert "Approve" in refused.json()["detail"]
        save(owner, target, [SHARED])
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
        "parts": [
            {"title": "Opening", "minutes": 5},
            {"title": "Skills for the job", "minutes": 10},
            {"title": "Practical questions", "minutes": 3},
            {"title": "Your questions", "minutes": 2},
        ],
        "about": "The pay is 60,000 to 70,000 euros.",
        "state": "invited",
        "broke_off": False,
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
    assert claims.room_config.departure_timeout > 180  # as long as the interviewer waits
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
    db.execute(update(Interview).values(started_at=datetime.now(UTC) - timedelta(minutes=31)))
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
    save_plan(owner, job, [SHARED | {"text": "Not approved"}], approved=False)
    owner.put(job, json=JOB | {"title": "Changed"})
    response = browser().get(f"/api/interviewer/{interview_id(start(link))}", headers=INTERVIEWER)
    practical = [
        "What salary are you hoping for in your next job?",
        "What is your notice period, or when could you start?",
        "Can you travel once a month?",
    ]
    topic = [SHARED["text"], PERSONAL["text"]]
    parts = [
        ("opening", "Opening", 300, [], 0),
        ("topic", "Skills for the job", 600, topic, 2),
        ("practical", "Practical questions", 180, practical, 3),
        ("closing", "Candidate's questions", 120, [], 0),
    ]
    names = ("kind", "title", "seconds", "questions", "fits")
    assert response.json()["parts"] == [dict(zip(names, part, strict=True)) for part in parts]
    assert response.json()["extra_time"] == 0
    assert response.json()["brief"] == {
        "company": "Harbor",
        "role": "Backend Developer",
        "level": "mid",
        "job_description": "Own the order service.",
        "looking_for": ["Designs reliable services (must have)", "Knows PostgreSQL (nice to have)"],
        "team_values": "We review each other's work every day.",
        "tell_candidates": "The pay is 60,000 to 70,000 euros.",
        "current_salary": False,
        "candidate": "Alex Morgan",
        "cv": "Alex Morgan, backend developer. Moved one large application to six services.",
    }
    assert "SECRET NOTE" not in response.text


def assignment(claims):
    return browser().get(f"/api/interviewer/{interview_id(claims)}", headers=INTERVIEWER).json()


def test_the_length_can_be_capped_to_save_credits(owner, candidate, monkeypatch):
    monkeypatch.setattr(settings, "max_interview_seconds", 240)
    link = create_link(owner, candidate)
    assert browser().get("/api/interview", headers=link).json()["minutes"] == 4
    # Every part shrinks by the same share.
    assert [part["seconds"] for part in assignment(start(link))["parts"]] == [60, 120, 36, 24]


def test_a_candidate_can_get_extra_time(owner, candidate):
    link = create_link(owner, candidate, extra_time=50)
    assert browser().get("/api/interview", headers=link).json()["minutes"] == 30
    given = assignment(start(link))
    assert [part["seconds"] for part in given["parts"]] == [450, 900, 270, 180]
    assert given["extra_time"] == 50
    refused = owner.post(f"{candidate}/interview", json={"days": 7, "extra_time": 900})
    assert refused.status_code == 422


def test_the_current_salary_is_only_asked_when_the_company_chose_it(owner, job, candidate):
    def asked():
        given = assignment(start(create_link(owner, candidate)))
        texts = [text for part in given["parts"] for text in part["questions"]]
        assert ("What is your current salary?" in texts) == given["brief"]["current_salary"]
        return given["brief"]["current_salary"]

    other = owner.post(
        "/api/jobs", json=JOB | {"practical": ["current_salary"], "practical_own": []}
    )
    url = f"/api/jobs/{other.json()['id']}"
    save_plan(owner, url, [SHARED])
    created = add_candidate(owner, other.json()["id"]).json()
    assert not asked()
    candidate = f"/api/candidates/{created['id']}"
    save_own(owner, candidate, [PERSONAL])
    assert asked()


def test_a_short_part_still_reaches_the_candidates_own_questions(owner, job, candidate):
    def questions(*texts):
        return [{"text": text, "good_answer": ""} for text in texts]

    parts = owner.get(job).json()["parts"]
    minutes = {"opening": 2, "topic-1": 3, "practical": 1, "closing": 1}
    parts = [part | {"minutes": minutes[part["id"]]} for part in parts]
    save_plan(owner, job, questions("job 1", "job 2", "job 3", "job 4"), parts=parts)
    save_own(owner, candidate, questions("own 1", "own 2"))

    # The company sees the same order as the interviewer gets, and how far it will come.
    shown = owner.get(candidate).json()["plan"]["parts"][1]
    order = ["job 1", "own 1", "job 2", "own 2", "job 3", "job 4"]
    assert [question["text"] for question in shown["questions"]] == order
    assert shown["fits"] == 3
    given = assignment(start(create_link(owner, candidate)))["parts"][1]
    assert (given["questions"], given["fits"]) == (order, 3)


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


def test_a_failure_on_our_side_is_remembered_and_told_to_both(owner, candidate, link):
    hand_in(start(link), ("candidate", "I built"), broke_off=True)
    assert owner.get(f"{candidate}/interview").json()["broke_off"] is True
    seen = browser().get("/api/interview", headers=link).json()
    assert (seen["state"], seen["broke_off"]) == ("finished", True)


def test_a_failure_before_the_first_answer_leaves_the_link_usable(owner, candidate, link):
    hand_in(start(link), ("interviewer", "Hello"), broke_off=True)
    seen = browser().get("/api/interview", headers=link).json()
    assert (seen["state"], seen["broke_off"]) == ("invited", False)


def test_the_transcript_finishes_the_interview_for_good(owner, candidate, link):
    claims = start(link)
    turns = [("interviewer", "Hello, are you ready?"), ("candidate", "Yes.")]
    hand_in(claims, *turns)
    hand_in(claims, ("candidate", "Something else"))
    saved = owner.get(f"{candidate}/interview").json()
    assert saved["state"] == "finished"
    assert saved["minutes"] == 20
    assert [(turn["speaker"], turn["text"]) for turn in saved["transcript"]] == turns
    assert SpokenTurn(**saved["transcript"][0]).at <= datetime.now(UTC)

    assert browser().get("/api/interview", headers=link).json()["state"] == "finished"
    assert browser().post("/api/interview/start", headers=link, json=START).status_code == 409
    assert owner.post(f"{candidate}/interview", json={"days": 7}).status_code == 409


def test_the_company_sees_how_far_the_interview_came(owner, candidate, link):
    hand_in(
        start(link),
        ("interviewer", "Tell me about yourself.", "Opening"),
        ("candidate", "I build APIs.", "Opening"),
        ("interviewer", "What failed?", "Skills for the job"),
    )
    saved = owner.get(f"{candidate}/interview").json()
    assert saved["transcript"][0]["part"] == "Opening"
    assert [part["title"] for part in saved["progress"] if part["reached"]] == ["Opening"]
    assert len(saved["progress"]) == 3  # without the candidate's own questions at the end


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
    save_own(owner, f"/api/candidates/{other}", [PERSONAL])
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


def test_the_list_of_jobs_counts_candidates_and_interviews(owner, job, candidate, link, stranger):
    job_id = job.rpartition("/")[2]
    add_candidate(owner, job_id, email="second@mail.com")
    empty = owner.post("/api/jobs", json=JOB | {"title": "Designer"}).json()

    def counts():
        rows = owner.get("/api/jobs").json()
        return {row["id"]: (row["approved"], row["candidates"], row["interviewed"]) for row in rows}

    assert counts() == {job_id: (True, 2, 0), empty["id"]: (False, 0, 0)}
    hand_in(start(link), ("candidate", "I split it up."))
    assert counts()[job_id] == (True, 2, 1)
    assert stranger.get("/api/jobs").json() == []
