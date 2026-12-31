"""Offline tests: no LiveKit connection and no model credits used."""

from agent import Interviewer


def test_interviewer_discloses_it_is_an_ai():
    assert "open about being an AI" in Interviewer().instructions
