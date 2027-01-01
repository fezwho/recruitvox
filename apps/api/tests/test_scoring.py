"""The model judges and the code checks. These tests give the code all kinds of answers."""

import pytest
from scored_interviews import DEVELOPER, DEVELOPER_STRONG, turns

from app import scoring
from app.model import ModelFailed
from app.scoring import COMMUNICATION, Answered, Judged, Judgement, Quote, score_interview

TALK = turns("""
Q: Hello Alex. What broke, Morgan?
A: The pedantic models. I didn't notice, so orders got lost.
Q: And Kubernetes? I have run it for ten years.
A: Alex here. Never used it.
""")
BRIEF = DEVELOPER | {
    "looking_for": [
        {"text": "Finds causes", "importance": "must"},
        {"text": "Kubernetes", "importance": "nice"},
    ]
}
SAID = Quote(line=2, text="orders got lost")


def judgement(*scores, quotes=(SAID,), **change):
    """One answer of the model, with the scores in the order of the criteria."""
    return Judgement(
        criteria=[
            Judged(criterion=number, quotes=list(quotes), reason=f"Reason {score}", score=score)
            for number, score in enumerate(scores, 1)
        ],
        questions=change.get("questions", []),
        summary=change.get("summary", f"Summary {scores}"),
    )


@pytest.fixture
def judges(monkeypatch):
    """Sets what each judge answers, and returns what they were asked."""
    asked = []

    def set_answers(*answers):
        left = list(answers)

        def ask(model, instructions, material, form):
            asked.append((instructions, material))
            answer = left.pop()
            if isinstance(answer, Exception):
                raise answer
            return answer

        monkeypatch.setattr(scoring, "ask", ask)
        return asked

    return set_answers


def scores(report):
    return [criterion.score for criterion in report.criteria]


def test_the_middle_score_counts(judges):
    judges(judgement(5, 1, 3), judgement(3, 2, 4), judgement(4, 2, 4))
    report = score_interview(BRIEF, TALK)
    assert scores(report) == [4, 2, 4]
    assert [c.text for c in report.criteria] == ["Finds causes", "Kubernetes", COMMUNICATION]
    assert [c.importance for c in report.criteria] == ["must", "nice", None]
    assert [c.reason for c in report.criteria] == ["Reason 4", "Reason 2", "Reason 4"]
    # From the judge who agrees with all of these scores.
    assert report.summary == "Summary (4, 2, 4)"


def test_a_must_counts_three_times_as_much_as_a_nice_to_have(judges):
    judges(*[judgement(5, 1, 2)] * 3)
    assert score_interview(BRIEF, TALK).overall == 3.6  # (3 x 5 + 1 + 2) / 5


def test_what_never_came_up_is_left_out_of_the_overall_score(judges):
    judges(*[judgement(4, None, 4)] * 3)
    report = score_interview(BRIEF, TALK)
    assert scores(report) == [4, None, 4]
    assert report.overall == 4.0
    assert report.criteria[1].quotes == []


def test_speaking_well_about_nothing_gives_no_overall_score(judges):
    judges(*[judgement(None, None, 5)] * 3)
    assert score_interview(BRIEF, TALK).overall is None


def test_one_judge_alone_cannot_give_a_score(judges):
    judges(judgement(5, None, 4), judgement(None, None, 4), judgement(None, None, 4))
    assert scores(score_interview(BRIEF, TALK)) == [None, None, 4]


@pytest.mark.parametrize(
    "quote",
    [
        Quote(line=2, text="I noticed it at once"),  # invented
        Quote(line=2, text="orders ... lost"),  # shortened
        Quote(line=2, text="rders got los"),  # not whole words
        Quote(line=3, text="I have run it for ten years"),  # the interviewer's words
        Quote(line=2, text=" ?! "),
    ],
)
def test_without_the_candidates_own_words_there_is_no_score(judges, quote):
    judges(*[judgement(5, 5, 5, quotes=[quote])] * 3)
    report = score_interview(BRIEF, TALK)
    assert scores(report) == [None, None, None]
    assert {criterion.reason for criterion in report.criteria} == {""}


@pytest.mark.parametrize("line", [2, 1, 4, 0, -1, 99])
def test_a_quote_is_found_even_if_its_line_or_punctuation_is_off(judges, line):
    quote = Quote(line=line, text=" i didn\u2019t notice so Orders got lost ")
    judges(*[judgement(3, 3, 3, quotes=[quote])] * 3)
    [found] = score_interview(BRIEF, TALK).criteria[0].quotes
    assert found.at.isoformat() == TALK[1]["at"]


def test_only_the_true_quotes_are_kept(judges):
    invented = Quote(line=2, text="I fixed it in an hour")
    judges(*[judgement(3, 3, 3, quotes=[invented, SAID])] * 3)
    assert [q.text for q in score_interview(BRIEF, TALK).criteria[0].quotes] == ["orders got lost"]


def test_every_criterion_and_question_appears_even_if_the_model_forgets_some(judges):
    answers = [
        Answered(question=3, asked=True, answer=" They talked. "),
        Answered(question=1, asked=False, answer="Made up"),
        Answered(question=9, asked=True, answer="There is no ninth question"),
    ]
    judges(*[judgement(4, questions=answers)] * 3)
    report = score_interview(BRIEF, TALK)
    assert scores(report) == [4, None, None]
    assert [(q.asked, q.answer) for q in report.questions] == [
        (False, ""),
        (False, ""),
        (True, "They talked."),
        (False, ""),
    ]


def test_one_failed_answer_is_fine_and_two_are_not(judges):
    judges(ModelFailed("Busy"), judgement(4, 4, 4), judgement(2, 4, 4))
    assert scores(score_interview(BRIEF, TALK)) == [2, 4, 4]  # the lower of two
    judges(ModelFailed("Busy"), ModelFailed("Busy"), judgement(4, 4, 4))
    with pytest.raises(ModelFailed):
        score_interview(BRIEF, TALK)


def test_the_model_sees_neither_the_cv_nor_the_name(judges):
    asked = judges(*[judgement(4, 4, 4)] * 3)
    score_interview(BRIEF, TALK)
    assert len(asked) == 3
    instructions, material = asked[0]
    assert "Backend Developer (mid level)" in instructions
    everything = instructions + "".join(material.values())
    assert "CV-ONLY-SECRET" not in everything
    assert "Morgan" not in everything
    # The candidate's own words stay as they are, so that quotes can be found.
    assert (
        material["transcript"].splitlines()[0]
        == "1. interviewer: Hello [name]. What broke, [name]?"
    )
    assert material["transcript"].splitlines()[3] == "4. candidate: Alex here. Never used it."
    assert f"3. {COMMUNICATION}" in material["criteria"]
    assert "A good answer: Measures before changing." in material["approved_questions"]


def test_a_real_looking_transcript_keeps_its_numbers(judges):
    asked = judges(*[judgement(4, 4, 4)] * 3)
    score_interview(DEVELOPER, DEVELOPER_STRONG)
    lines = asked[0][1]["transcript"].splitlines()
    assert [line.partition(".")[0] for line in lines] == [
        str(number) for number in range(1, len(DEVELOPER_STRONG) + 1)
    ]
