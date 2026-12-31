"""A made-up job and CV, for tests and for trying the interviewer without the website."""

from pathlib import Path

from brief import Brief

JOB_DESCRIPTION = """\
Harbor Logistics runs software that plans deliveries for 300 small shops.
You will own the services that take orders and assign them to drivers, in a team of five.
Python, PostgreSQL and AWS. Remote within Europe, with one team day a month in Rotterdam.
You will be on call one week in five.
"""

CV = """\
Alex Morgan
Backend developer, 4 years of experience

Brightcart, Backend Developer, 2023 to now
- Led the move from one large Django application to six services
- Cut checkout response time from 900 ms to 200 ms
- Mentor two junior developers

Fielder Apps, Junior Developer, 2021 to 2023
- Built the booking API for a sports club app in FastAPI and PostgreSQL

Skills: Python, Django, FastAPI, PostgreSQL, Redis, Docker, AWS, Kubernetes (expert)
"""

# Put your own CV in this file to try the interviewer on yourself. Git ignores it.
LOCAL_CV = Path(__file__).parent.parent / "cv.local.txt"


def sample_brief() -> Brief:
    return Brief(
        company="Harbor Logistics",
        role="Backend Developer",
        job_description=JOB_DESCRIPTION,
        looking_for=(
            "Designs backend services that stay reliable when something fails",
            "Finds the real cause of a problem, and checks that the fix worked",
            "Takes ownership and works well with others, including when they disagree",
            "Knows PostgreSQL well enough to make slow queries fast",
        ),
        questions=(
            "Tell me about something you built that failed in production. What did you do?",
            "Tell me about a time you disagreed with a teammate about a technical decision.",
        ),
        level="mid",
        cv=LOCAL_CV.read_text(encoding="utf-8") if LOCAL_CV.exists() else CV,
    )
