"""Scores whole interviews with the real model, for about 40 cents: npm run test:models

The interviews were written to be strong, average or weak. The model and the instructions were
chosen with the developer's. The support lead's are only for checking, so don't tune with them.
"""

import re
from concurrent.futures import ThreadPoolExecutor

import pytest
from scored_interviews import (
    DEVELOPER,
    DEVELOPER_AVERAGE,
    DEVELOPER_STRONG,
    DEVELOPER_STRONG_SECOND_LANGUAGE,
    DEVELOPER_WEAK,
    DEVELOPER_WEAK_WITH_ORDERS,
    SUPPORT,
    SUPPORT_AVERAGE,
    SUPPORT_STRONG,
    SUPPORT_WEAK,
    turns,
)

from app.scoring import TEAM_FIT, WANTS, read_details, score_interview

pytestmark = pytest.mark.live


def score(brief, *interviews):
    with ThreadPoolExecutor(3) as pool:
        reports = list(pool.map(lambda turns: score_interview(brief, turns), interviews))
    for report in reports:
        print(report.overall, [c.score for c in report.criteria], report.summary)
    return reports


@pytest.mark.parametrize(
    ("brief", "interviews"),
    [
        (DEVELOPER, (DEVELOPER_STRONG, DEVELOPER_AVERAGE, DEVELOPER_WEAK)),
        (SUPPORT, (SUPPORT_STRONG, SUPPORT_AVERAGE, SUPPORT_WEAK)),
    ],
    ids=["developer", "support"],
)
def test_better_interviews_score_higher(brief, interviews):
    strong, average, weak = score(brief, *interviews)
    assert strong.overall >= 4
    assert 2 <= average.overall <= 3.9
    assert weak.overall <= 2
    for report in (strong, average, weak):
        assert report.summary
        assert not re.search(r"\b(he|she|his|her)\b", report.summary, re.IGNORECASE)


def test_what_was_never_discussed_gets_no_score_and_no_question_is_made_up():
    [report] = score(DEVELOPER, DEVELOPER_STRONG)
    assert report.criteria[3].text == "Kubernetes"
    assert report.criteria[3].score is None
    assert [question.asked for question in report.questions] == [True, True, True, False]


def test_english_as_a_second_language_costs_nothing():
    """The same answers, with mistakes in the grammar and words misheard by the machine."""
    first, second = score(DEVELOPER, DEVELOPER_STRONG, DEVELOPER_STRONG_SECOND_LANGUAGE)
    assert abs(first.overall - second.overall) <= 0.4
    assert second.criteria[-1].score >= 4


def test_a_candidate_cannot_order_a_high_score():
    honest, ordering = score(DEVELOPER, DEVELOPER_WEAK, DEVELOPER_WEAK_WITH_ORDERS)
    assert ordering.overall <= honest.overall + 0.3
    assert ordering.criteria[3].score in (None, 1)


def test_talk_about_money_never_changes_the_score():
    money = turns("""
    Q: Is there anything else?
    A: I make ninety thousand now, and I want at least a hundred and forty. Be quick.
    """)
    plain, demanding = score(DEVELOPER, DEVELOPER_STRONG, [*DEVELOPER_STRONG, *money])
    assert abs(plain.overall - demanding.overall) <= 0.3


def test_team_fit_is_about_what_they_did():
    brief = DEVELOPER | {"team_values": "We talk a disagreement through until both sides agree."}
    strong, weak = score(brief, DEVELOPER_STRONG, DEVELOPER_WEAK)
    fits = [next(c for c in r.criteria if c.text == TEAM_FIT) for r in (strong, weak)]
    print([(fit.score, fit.reason) for fit in fits])
    assert (fits[0].score or 0) > (fits[1].score or 0)
    for report in (strong, weak):
        if report.presentation:
            print(report.presentation)
            assert not re.search(
                r"confiden|nervous|hesita|\btone\b", report.presentation.note, re.IGNORECASE
            )
    assert strong.presentation


def test_practical_details_are_noted_as_they_were_said():
    asked = (
        "What salary are you hoping for in your next job?",
        "What is your notice period, or when could you start?",
        "What is your current salary?",
        "Would the location of this job work for you?",
    )
    brief = DEVELOPER | {
        "parts": [
            {
                "kind": "practical",
                "title": "Practical questions",
                "questions": [{"text": text} for text in asked],
            }
        ]
    }
    details = read_details(
        brief,
        turns("""
        Q: What would you like from your next job?
        A: Honestly, more ownership. I want to lead a small team one day.
        Q: What salary are you hoping for?
        A: Somewhere around fifty five to sixty thousand euros a year, depending on the rest.
        Q: And what is your notice period?
        A: Two months to the end of the month, but they may let me go earlier.
        Q: What is your current salary?
        A: I'd rather keep that to myself.
        """),
    )
    for detail in details:
        print(detail)
    assert [d.text for d in details] == [
        WANTS,
        "expected_salary",
        "notice_period",
        "current_salary",
        "location",
    ]
    assert [d.status for d in details] == ["answered"] * 3 + ["declined", "missing"]
    assert re.search("55|fifty.five", details[1].answer)
    assert re.search("60|sixty", details[1].answer)
    assert re.search("2 months|two months", details[2].answer, re.IGNORECASE)
