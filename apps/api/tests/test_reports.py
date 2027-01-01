"""When a report is written, who can start it, and who can read it."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, select, update
from test_candidates import add_candidate
from test_interviews import (  # noqa: F401
    PERSONAL,
    candidate,
    create_link,
    hand_in,
    job,
    link,
    livekit_settings,
    start,
)

from app import reports
from app.model import ModelFailed
from app.models import Interview
from app.scoring import AskedQuestion, Criterion, Evidence, Report

ANSWER = ("candidate", "Our worker charged people twice.")


def report(overall=3.8):
    quote = Evidence(text="charged people twice", at=datetime(2027, 1, 5, 10, tzinfo=UTC))
    return Report(
        overall=overall,
        summary="Found a real cause.",
        criteria=[
            Criterion(
                text="Finds causes", importance="must", score=4, reason="Specific.", quotes=[quote]
            )
        ],
        questions=[AskedQuestion(text="What failed?", asked=True, answer="A payment worker.")],
    )


@pytest.fixture
def scored(monkeypatch):
    """Scoring works. Returns what was scored."""
    calls = []

    def score(brief, turns):
        calls.append((brief, turns))
        return report()

    monkeypatch.setattr(reports, "score_interview", score)
    return calls


def interview(client, url):
    return client.get(f"{url}/interview").json()


def test_handing_in_the_transcript_writes_the_report(owner, candidate, link, scored):  # noqa: F811
    claims = start(link)
    assert interview(owner, candidate)["report_state"] is None
    hand_in(claims, ("interviewer", "What failed?"), ANSWER)

    result = interview(owner, candidate)
    assert result["report_state"] == "ready"
    assert result["score"] == 3.8
    assert result["report"]["criteria"][0]["quotes"][0]["text"] == "charged people twice"
    [(brief, turns)] = scored
    assert brief["questions"][1]["good_answer"] == PERSONAL["good_answer"]
    assert [turn["speaker"] for turn in turns] == ["interviewer", "candidate"]

    hand_in(claims, ANSWER)  # sent twice, scored once
    assert len(scored) == 1


def test_the_turns_are_scored_in_the_order_they_were_said(link, db, scored, monkeypatch):  # noqa: F811
    monkeypatch.setattr(
        "test_interviews.now", iter(["2027-01-05T10:00:09Z", "2027-01-05T10:00:02Z"]).__next__
    )
    hand_in(start(link), ("candidate", "Second"), ("interviewer", "First"))
    assert [turn["text"] for turn in scored[0][1]] == ["First", "Second"]


@pytest.mark.parametrize("error", [ModelFailed("Busy"), RuntimeError("A mistake in our code")])
def test_a_failed_report_can_be_started_again(owner, candidate, link, monkeypatch, error):  # noqa: F811
    def fail(brief, turns):
        raise error

    monkeypatch.setattr(reports, "score_interview", fail)
    hand_in(start(link), ANSWER)
    result = interview(owner, candidate)
    assert (result["state"], result["report_state"]) == ("finished", "missing")
    assert (result["report"], result["score"]) == (None, None)
    assert result["transcript"]

    monkeypatch.setattr(reports, "score_interview", lambda brief, turns: report())
    assert owner.post(f"{candidate}/interview/report").status_code == 204
    assert interview(owner, candidate)["report_state"] == "ready"


def test_nobody_can_ask_again_until_they_like_the_score(owner, candidate, link, scored):  # noqa: F811
    hand_in(start(link), ANSWER)
    assert owner.post(f"{candidate}/interview/report").status_code == 409
    assert len(scored) == 1


def test_only_one_report_is_written_at_a_time(owner, candidate, link, db, scored, monkeypatch):  # noqa: F811
    monkeypatch.setattr(reports, "write", lambda interview_id: None)  # still busy
    hand_in(start(link), ANSWER)
    assert interview(owner, candidate)["report_state"] == "writing"
    assert owner.post(f"{candidate}/interview/report").status_code == 409

    # The server stopped halfway. After a while, a person can start it again.
    db.execute(update(Interview).values(report_started_at=datetime.now(UTC) - timedelta(minutes=6)))
    db.commit()
    assert interview(owner, candidate)["report_state"] == "missing"
    assert owner.post(f"{candidate}/interview/report").status_code == 204
    assert owner.post(f"{candidate}/interview/report").status_code == 409


def test_no_report_before_the_interview_is_finished(owner, candidate, link, scored):  # noqa: F811
    assert owner.post(f"{candidate}/interview/report").status_code == 409
    start(link)
    assert owner.post(f"{candidate}/interview/report").status_code == 409
    assert scored == []


def test_an_interview_deleted_meanwhile_stays_deleted(link, db, monkeypatch):  # noqa: F811
    def deleted_halfway(brief, turns):
        db.execute(delete(Interview))
        db.commit()
        return report()

    monkeypatch.setattr(reports, "score_interview", deleted_halfway)
    hand_in(start(link), ANSWER)
    assert db.scalar(select(Interview)) is None


def test_who_can_read_and_start_a_report(owner, viewer, stranger, candidate, link):  # noqa: F811
    hand_in(start(link), ANSWER)  # fails, because tests don't ask the model
    url = f"{candidate}/interview/report"
    assert viewer.post(url).status_code == 403
    assert stranger.post(url).status_code == 404
    assert viewer.get(f"{candidate}/interview").json()["report_state"] == "missing"
    assert stranger.get(f"{candidate}/interview").status_code == 404


def test_the_best_candidates_come_first(owner, job, candidate, link, monkeypatch):  # noqa: F811
    job_id = job.rpartition("/")[2]
    add_candidate(owner, job_id, name="Not interviewed", email="later@mail.com")
    for name, overall in (("Low", 2.1), ("High", 4.6), ("No evidence", None)):
        created = add_candidate(owner, job_id, name=name, email=f"{overall}@mail.com").json()
        url = f"/api/candidates/{created['id']}"
        owner.put(f"{url}/questions", json={"questions": [PERSONAL], "approved": True})
        monkeypatch.setattr(reports, "score_interview", lambda *_, score=overall: report(score))
        hand_in(start(create_link(owner, url)), ANSWER)
    listed = owner.get(f"{job}/candidates").json()
    assert [c["name"] for c in listed][:2] == ["High", "Low"]
    assert [c["interview"] and c["interview"]["score"] for c in listed] == [4.6, 2.1] + [None] * 3
