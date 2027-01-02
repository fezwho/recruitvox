"""Emails that RecruitVox sends. While developing, Mailpit catches them all: http://localhost:8025."""

import html
import logging
import smtplib
import ssl
from datetime import datetime
from email.headerregistry import Address
from email.message import EmailMessage
from enum import StrEnum

from app.config import settings
from app.models import Role


class Delivery(StrEnum):
    sent = "sent"
    caught = "caught"  # by Mailpit on this computer, so it reached nobody
    failed = "failed"


log = logging.getLogger(__name__)

ROLES = {
    Role.owner: "You will manage the team, jobs and candidates.",
    Role.recruiter: "You will manage jobs and candidates.",
    Role.viewer: "You will be able to see jobs, candidates and interviews.",
}


def send_interview_link(
    *,
    to: str,
    name: str,
    company: str,
    role: str,
    minutes: int,
    until: datetime,
    token: str,
    reply_to: str,
) -> Delivery:
    return _send(
        to=to,
        company=company,
        reply_to=reply_to,
        subject=f"Your interview for {role} at {company}",
        before=[
            f"Hello {name},",
            f"{company} invites you to a video interview for {role}. You will talk with an AI "
            f"interviewer, not a person, for about {minutes} minutes. The interview is recorded "
            "for the company.",
            "Take it whenever it suits you. You need a computer with a camera and a microphone, "
            "and a quiet place.",
        ],
        action="Open the interview",
        link=f"{settings.website_url}/interview#{token}",
        after=f"The link is only for you and works until {_moment(until)}.",
    )


def send_team_invite(
    *,
    to: str,
    company: str,
    role: Role,
    until: datetime,
    token: str,
    invited_by: str,
    reply_to: str,
) -> Delivery:
    return _send(
        to=to,
        company=company,
        reply_to=reply_to,
        subject=f"Join {company} on RecruitVox",
        before=[
            f"{invited_by} invites you to join {company} on RecruitVox, where the team runs its "
            f"video interviews. {ROLES[role]}",
        ],
        action="Join the team",
        link=f"{settings.website_url}/join#{token}",
        after=f"The link is only for you, works once, and ends on {_moment(until)}. If you didn't "
        "expect this email, you can ignore it.",
    )


# The next three go to addresses that anyone can type into a form. They contain nothing that this
# person wrote, or RecruitVox could be used to send a stranger any message.


def send_code(*, to: str, code: str, minutes: int) -> Delivery:
    return _send(
        to=to,
        subject=f"{code} is your RecruitVox code",
        before=[f"Your code is {code}. Enter it on the page where you created your account."],
        after=f"It works for {minutes} minutes. If you didn't create an account, you can ignore "
        "this email.",
    )


def send_password_reset(*, to: str, token: str) -> Delivery:
    return _send(
        to=to,
        subject="Choose a new password for RecruitVox",
        before=["Someone asked for a new password for your RecruitVox account."],
        action="Choose a new password",
        link=f"{settings.website_url}/reset#{token}",
        after="The link works once, for 1 hour. If it wasn't you, ignore this email. Your "
        "password stays the same.",
    )


def send_password_changed(*, to: str) -> Delivery:
    return _send(
        to=to,
        subject="Your RecruitVox password was changed",
        before=["Your password was changed, and every device was logged out."],
        action="Choose a new password",
        link=f"{settings.website_url}/forgot",
        after="If it wasn't you, choose a new one right away.",
    )


def _send(
    *,
    to: str,
    subject: str,
    before: list[str],
    after: str,
    action: str = "",
    link: str = "",
    company: str = "",
    reply_to: str = "",
) -> Delivery:
    """Never raises. When it fails, the caller tells the person what to do instead."""
    try:
        message = EmailMessage()
        # A header is one line. A name with a line break could otherwise add headers of its own.
        message["Subject"] = _one_line(subject)
        sender = settings.mail_from or settings.smtp_username or "recruitvox@localhost"
        message["From"] = Address(
            _one_line(f"{company} via RecruitVox") if company else "RecruitVox", addr_spec=sender
        )
        message["To"] = to
        if reply_to:
            message["Reply-To"] = reply_to
        plain_link = [f"{action}:\n{link}"] if link else []
        message.set_content("\n\n".join([*before, *plain_link, after]))
        paragraphs = "".join(f"<p>{html.escape(text)}</p>" for text in before)
        button = (
            f'<p style="margin:24px 0"><a href="{html.escape(link)}" '
            'style="display:inline-block;padding:10px 16px;border-radius:6px;'
            'background:#000;color:#fff;text-decoration:none">'
            f"{html.escape(action)}</a></p>"
        )
        message.add_alternative(
            '<div style="max-width:34rem;font:16px/1.5 sans-serif">'
            f"{paragraphs}{button if link else ''}<p>{html.escape(after)}</p></div>",
            subtype="html",
        )
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
            if settings.smtp_username:
                # Fails when the server has no encryption, so the password never travels openly.
                server.starttls(context=ssl.create_default_context())
                server.login(settings.smtp_username, settings.smtp_password)
            server.send_message(message)
    except (OSError, ValueError) as error:  # OSError includes every error of smtplib
        # Without the message itself, because it holds the secret link.
        log.error("Could not send an email: %s", type(error).__name__)
        return Delivery.failed
    here = settings.smtp_host in ("127.0.0.1", "localhost")
    return Delivery.caught if here else Delivery.sent


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _moment(at: datetime) -> str:
    return f"{at:%B} {at.day}, {at.year} at {at:%H:%M} UTC"
