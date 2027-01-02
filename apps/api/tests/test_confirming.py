"""Proving that an email address is yours: the code after signing up, and a new password."""

import re
from datetime import UTC, datetime, timedelta

import pytest
from conftest import PASSWORD, browser, emailed_code
from sqlalchemy import select, update
from test_team import invite, join

from app.models import EmailSecret, User

NEW_PASSWORD = "a much better password"


def sign_up(email="new@harbor.com", company="Harbor", password=PASSWORD):
    client = browser()
    body = {"company_name": company, "name": "New", "email": email, "password": password}
    return client, client.post("/api/signup", json=body)


def confirm(client, code):
    return client.post("/api/confirm", json={"code": code})


def log_in(email="owner@harbor.com", password=PASSWORD):
    client = browser()
    return client, client.post("/api/login", json={"email": email, "password": password})


def ask_reset(email="owner@harbor.com"):
    return browser().post("/api/password/forgot", json={"email": email})


def reset_token(message):
    return re.search(r"https://recruitvox\.test/reset#([\w-]+)", message.as_string())[1]


def reset(token, password=NEW_PASSWORD):
    return browser().post("/api/password/reset", json={"token": token, "password": password})


def run_out(db):
    db.execute(update(EmailSecret).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
    db.commit()


def test_a_new_account_can_do_nothing_until_the_email_is_confirmed(db, mailbox):
    client, signed_up = sign_up()
    assert signed_up.json() == {"emailed": "caught"}
    assert client.get("/api/me").json()["email_confirmed"] is False
    assert client.get("/api/jobs").status_code == 403
    assert invite(client).status_code == 403
    assert mailbox.messages[0]["To"] == "new@harbor.com"
    assert confirm(client, emailed_code()).status_code == 204
    assert client.get("/api/me").json()["email_confirmed"] is True
    assert client.get("/api/jobs").status_code == 200


def test_the_code_email_contains_nothing_that_the_visitor_wrote(db, mailbox):
    sign_up(company="Visit evil example")
    [message] = mailbox.messages
    assert "evil" not in message.as_string()
    assert "Reply-To" not in message


def test_wrong_old_and_other_peoples_codes_are_refused(db):
    client, _ = sign_up()
    code = emailed_code()
    other, _ = sign_up("other@harbor.com")
    assert confirm(other, code).status_code == 422
    assert confirm(client, f"{(int(code) + 1) % 1_000_000:06}").status_code == 422
    assert client.post("/api/confirm/send").json() == {"emailed": "caught"}
    assert confirm(client, code).status_code == 422
    run_out(db)
    client.post("/api/confirm/send")
    run_out(db)
    assert confirm(client, emailed_code()).status_code == 422
    assert confirm(browser(), code).status_code == 401


def test_codes_cannot_be_guessed(db):
    client, _ = sign_up()
    code = emailed_code()
    wrong = f"{(int(code) + 1) % 1_000_000:06}"
    assert [confirm(client, wrong).status_code for _ in range(10)] == [422] * 10
    assert confirm(client, code).status_code == 429


def test_only_a_few_codes_are_sent(db, mailbox):
    client, _ = sign_up()
    assert [client.post("/api/confirm/send").status_code for _ in range(5)] == [200] * 4 + [429]
    assert len(mailbox.messages) == 5


def test_a_confirmed_account_gets_no_more_codes(owner):
    assert owner.post("/api/confirm/send").status_code == 409


def test_sign_up_says_when_the_email_could_not_be_sent(db, mailbox):
    mailbox.broken = ConnectionRefusedError()
    client, signed_up = sign_up()
    assert signed_up.json() == {"emailed": "failed"}
    mailbox.broken = None
    client.post("/api/confirm/send")
    assert confirm(client, emailed_code()).status_code == 204


def test_an_unconfirmed_account_does_not_hold_the_address(db, owner):
    squatter, _ = sign_up(password="the squatter's password")
    squatters_code = emailed_code()
    real, signed_up = sign_up(company="Real")
    assert signed_up.status_code == 201
    assert squatter.get("/api/me").status_code == 401
    assert confirm(real, squatters_code).status_code == 422
    # An invite gets through too.
    created = invite(owner, "new@harbor.com")
    assert created.status_code == 201
    assert join(created.json()["token"]).json()["email_confirmed"] is True
    assert len(list(db.scalars(select(User).where(User.email == "new@harbor.com")))) == 1


def test_a_confirmed_account_keeps_its_address(owner):
    _, signed_up = sign_up("owner@harbor.com")
    assert signed_up.status_code == 409
    assert owner.get("/api/jobs").status_code == 200


def test_a_forgotten_password_is_replaced_through_the_email(owner, mailbox):
    assert ask_reset("OWNER@harbor.com").status_code == 204
    message = mailbox.messages.pop()
    assert message["To"] == "owner@harbor.com"
    token = reset_token(message)
    preview = browser().post("/api/password/reset/preview", json={"token": token})
    assert preview.json() == {"email": "owner@harbor.com"}
    assert reset(token, "too short").status_code == 422
    assert reset(token).status_code == 204
    # Every device is out, the old password is too, and the person hears about it.
    assert owner.get("/api/me").status_code == 401
    assert log_in()[1].status_code == 401
    assert log_in(password=NEW_PASSWORD)[1].status_code == 200
    assert mailbox.messages[0]["Subject"] == "Your RecruitVox password was changed"
    assert reset(token).status_code == 404  # it works once


def test_asking_for_a_new_password_never_says_who_has_an_account(owner, mailbox):
    known, unknown = ask_reset(), ask_reset("nobody@harbor.com")
    assert (known.status_code, known.content) == (unknown.status_code, unknown.content)
    assert [message["To"] for message in mailbox.messages] == ["owner@harbor.com"]


def test_old_replaced_and_made_up_reset_links_are_refused(owner, db, mailbox):
    ask_reset()
    first = reset_token(mailbox.messages.pop())
    ask_reset()
    second = reset_token(mailbox.messages.pop())
    assert reset(first).status_code == 404
    run_out(db)
    assert reset(second).status_code == 404
    assert reset("made-up").status_code == 404
    assert owner.get("/api/me").status_code == 200


def test_a_reset_link_and_a_code_are_not_interchangeable(db, mailbox):
    client, _ = sign_up()
    code = emailed_code()
    user_id = client.get("/api/me").json()["id"]
    assert reset(f"{user_id} {code}").status_code == 404


def test_a_reset_lets_in_someone_who_guessed_too_often(owner, mailbox):
    for _ in range(10):
        log_in(password="wrong password 123")
    assert log_in()[1].status_code == 429
    ask_reset()
    reset(reset_token(mailbox.messages.pop(0)))
    assert log_in(password=NEW_PASSWORD)[1].status_code == 200


def test_a_reset_confirms_the_email(db, mailbox):
    sign_up()
    emailed_code()
    ask_reset("new@harbor.com")
    reset(reset_token(mailbox.messages.pop(0)))
    client, _ = log_in("new@harbor.com", NEW_PASSWORD)
    assert client.get("/api/jobs").status_code == 200


@pytest.mark.parametrize("email", ["owner@harbor.com", "nobody@harbor.com"])
def test_nobody_gets_flooded_with_reset_emails(owner, email):
    assert [ask_reset(email).status_code for _ in range(4)] == [204] * 3 + [429]
