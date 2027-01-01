"""Dividing the time. Every interview must add up to what the company asked for."""

import pytest

from app.drafting import question_counts
from app.plan import Part, default_parts, make_plan, parts_to_draft, refit, split

LENGTHS = (5, 10, 15, 20, 30, 45, 60)


def minutes(parts):
    return [part.minutes for part in parts]


def kinds(parts):
    return [part.kind for part in parts]


@pytest.mark.parametrize("length", LENGTHS)
@pytest.mark.parametrize("practical", [0, 1, 2, 5, 10])
def test_the_parts_add_up_to_the_length(length, practical):
    for parts in (default_parts(length, practical), parts_to_draft(length, practical)):
        assert sum(minutes(parts)) == length
        assert min(minutes(parts)) >= 1
        assert ("practical" in kinds(parts)) == bool(practical)
        assert kinds(parts)[0] == "opening"
        assert kinds(parts)[-1] == "closing"


def test_twenty_minutes_look_like_an_interview():
    parts = parts_to_draft(20, 3)
    assert kinds(parts) == ["opening", "topic", "topic", "practical", "closing"]
    assert minutes(parts) == [5, 5, 5, 3, 2]
    assert question_counts(parts) == (2, [2, 1], 1)


def test_longer_interviews_get_more_topics_and_questions():
    topics = [kinds(parts_to_draft(length, 2)).count("topic") for length in LENGTHS]
    assert topics == [1, 1, 2, 2, 4, 6, 6]
    for length in LENGTHS:
        opening, in_topics, personal = question_counts(parts_to_draft(length, 2))
        # Never so many that they can't be asked, and enough to fill the time.
        assert opening + sum(in_topics) + personal <= max(4, length / 2)
        assert min(in_topics) >= 1


def test_a_new_length_keeps_the_companys_own_plan():
    parts = default_parts(20, 2, ["Frontend", "Backend"])
    own = [
        part.model_copy(update={"minutes": m})
        for part, m in zip(parts, (3, 10, 3, 2, 2), strict=True)
    ]
    longer = refit(own, 40, 2)
    assert [part.title for part in longer] == [part.title for part in own]
    assert minutes(longer) == [6, 20, 6, 4, 4]
    assert refit(own, 20, 2) == own


def test_practical_questions_come_and_go_with_their_part():
    parts = default_parts(20, 0, ["Frontend", "Backend"])
    added = refit(parts, 20, 2)
    assert kinds(added) == ["opening", "topic", "topic", "practical", "closing"]
    removed = refit(added, 20, 0)
    assert kinds(removed) == ["opening", "topic", "topic", "closing"]
    assert sum(minutes(added)) == sum(minutes(removed)) == 20


def test_a_very_short_interview_drops_topics():
    parts = default_parts(60, 2, ["A", "B", "C", "D", "E", "F"])
    short = refit(parts, 5, 2)
    assert minutes(short) == [1] * 5
    assert [part.title for part in short if part.kind == "topic"] == ["A", "B"]


def test_a_question_without_a_known_topic_is_not_lost():
    parts = default_parts(20, 0, ["Frontend", "Backend"])
    questions = [
        {"part": "opening", "text": "Who are you?", "good_answer": ""},
        {"part": "topic-2", "text": "Why six services?", "good_answer": ""},
        {"part": "deleted", "text": "What broke?", "good_answer": ""},
        {"text": "From before there were parts", "good_answer": ""},
    ]
    plan = make_plan(parts, questions, [], [])
    assert [[question.text for question in part.questions] for part in plan.parts] == [
        ["Who are you?"],
        ["What broke?", "From before there were parts"],
        ["Why six services?"],
        [],
    ]


def test_splitting_follows_the_weights():
    assert split(10, [1, 1, 3]) == [2, 2, 6]
    assert split(3, [1, 1, 50]) == [1, 1, 1]
    assert split(7, [1, 1]) in ([4, 3], [3, 4])


def test_an_old_job_gets_one_topic():
    assert Part.model_validate({"id": "a", "kind": "topic", "title": "A", "minutes": 1})
