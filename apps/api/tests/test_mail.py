import re
import smtplib

import pytest
from conftest import browser
from test_interviews import candidate, create_link, job, livekit_settings  # noqa: F401
from test_team import invite

from app.config import settings


def texts(message):
    return [part.get_content() for part in message.walk() if not part.is_multipart()]


def secret(message, page):
    """The secret in the link, which must be the same in both versions of the email."""
    found = {
        re.search(rf"https://recruitvox\.test/{page}#([\w-]+)", text)[1] for text in texts(message)
    }
    [only] = found
    return only


def test_the_candidate_gets_the_link_by_email(owner, candidate, mailbox):  # noqa: F811
    created = owner.post(f"{candidate}/interview", json={"days": 7}).json()
    assert created["emailed"] == "caught"  # Mailpit took it, so nobody got it
    [message] = mailbox.messages
    assert message["To"] == owner.get(candidate).json()["email"]
    assert message["Reply-To"] == "owner@harbor.com"
    assert message["From"].addresses[0].display_name == "Harbor via RecruitVox"
    link = {"Authorization": f"Bearer {secret(message, 'interview')}"}
    assert browser().get("/api/interview", headers=link).status_code == 200
    # They learn what to expect, but not what they will be asked.
    assert all("AI interviewer" in text and "recorded" in text for text in texts(message))
    assert "Why six services?" not in message.as_string()


def test_an_invited_teammate_gets_the_link_by_email(owner, mailbox):
    assert invite(owner, "new@harbor.com").json()["emailed"] == "caught"
    [message] = mailbox.messages
    assert message["To"] == "new@harbor.com"
    preview = browser().post("/api/join/preview", json={"token": secret(message, "join")})
    assert preview.json()["company_name"] == "Harbor"


@pytest.mark.parametrize(
    "error", [ConnectionRefusedError(), TimeoutError(), smtplib.SMTPAuthenticationError(535, b"no")]
)
def test_a_broken_mail_server_still_leaves_a_working_link(owner, mailbox, caplog, error):
    mailbox.broken = error
    created = invite(owner)
    assert created.status_code == 201
    assert created.json()["emailed"] == "failed"
    token = created.json()["token"]
    assert browser().post("/api/join/preview", json={"token": token}).status_code == 200
    assert "Could not send an email" in caplog.text
    assert token not in caplog.text


def test_nothing_is_emailed_when_the_request_is_refused(owner, viewer, stranger, mailbox):
    mailbox.messages.clear()
    assert invite(viewer).status_code == 403
    assert invite(owner, "owner@rival.com").status_code == 409
    assert mailbox.messages == []


def test_names_cannot_add_headers_or_html(owner, candidate, mailbox):  # noqa: F811
    job_id = owner.get(candidate).json()["job"]["id"]
    job_body = owner.get(f"/api/jobs/{job_id}").json()
    title = "Dev\r\nBcc: everyone@example.com <b>x</b>"
    fields = ("level", "interview_minutes", "description", "looking_for")
    changed = {key: job_body[key] for key in fields} | {"title": title}
    assert owner.put(f"/api/jobs/{job_id}", json=changed).status_code == 200
    for target in (f"/api/jobs/{job_id}", candidate):
        questions = owner.get(target).json()["questions"]
        body = {"questions": questions, "approved": True}
        assert owner.put(f"{target}/questions", json=body).status_code == 200
    create_link(owner, candidate)
    [message] = mailbox.messages
    assert message["Bcc"] is None
    assert "\n" not in message["Subject"]
    assert "<b>" not in texts(message)[1]


def test_the_password_is_only_sent_over_an_encrypted_connection(owner, mailbox, monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_username", "recruitvox@example.com")
    monkeypatch.setattr(settings, "smtp_password", "app-password")
    assert invite(owner).json()["emailed"] == "sent"
    assert mailbox.steps == [
        "smtp.example.com:587",
        "encrypted",
        "recruitvox@example.com app-password",
    ]
    assert mailbox.messages[0]["From"].addresses[0].addr_spec == "recruitvox@example.com"
