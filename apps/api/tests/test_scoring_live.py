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
)

from app.scoring import score_interview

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
