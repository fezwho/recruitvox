"""Offline tests: no LiveKit connection and no model credits used."""

import asyncio

import pytest

import clock
from agent import Interviewer


def test_interviewer_discloses_it_is_an_ai():
    assert "open about being an AI" in Interviewer().instructions


def test_time_limit_comes_from_our_api():
    assert clock.interview_seconds('{"interview_seconds": 90}') == 90


def test_time_limit_defaults_to_four_minutes():
    assert clock.interview_seconds("") == 240


class FakeSession:
    """Records what the clock does, in order."""

    def __init__(self):
        self.events = []
        self.input = self

    def set_audio_enabled(self, enabled):
        self.events.append(f"listening={enabled}")

    async def interrupt(self, *, force):
        self.events.append("interrupt")

    async def say(self, text, *, allow_interruptions):
        assert not allow_interruptions
        self.events.append(text)

    def shutdown(self, *, drain):
        self.events.append("shutdown")


@pytest.fixture
def short_wrap_up(monkeypatch):
    monkeypatch.setattr(clock, "WRAP_UP_SECONDS", 0.1)


@pytest.mark.usefixtures("short_wrap_up")
async def test_clock_wraps_up_then_says_goodbye_and_ends():
    session, agent = FakeSession(), Interviewer()
    task = asyncio.create_task(clock.run_clock(session, agent, 0.2))

    await asyncio.sleep(0.15)
    assert "almost over" in agent.instructions
    assert session.events == []

    await task
    assert session.events == ["listening=False", "interrupt", clock.GOODBYE, "shutdown"]


@pytest.mark.usefixtures("short_wrap_up")
async def test_call_still_ends_when_the_goodbye_fails(monkeypatch):
    session = FakeSession()

    async def broken_say(*args, **kwargs):
        raise RuntimeError("speech service down")

    monkeypatch.setattr(session, "say", broken_say)
    await clock.run_clock(session, Interviewer(), 0.1)
    assert session.events[-1] == "shutdown"


@pytest.mark.usefixtures("short_wrap_up")
async def test_clock_stops_when_the_candidate_leaves():
    session = FakeSession()
    task = asyncio.create_task(clock.run_clock(session, Interviewer(), 0.2))
    await asyncio.sleep(0.05)
    task.cancel()
    await asyncio.sleep(0.25)
    assert session.events == []
