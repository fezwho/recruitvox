"""The interviewer's side of the conversation with our API."""

from types import SimpleNamespace

import pytest
from aiohttp import ClientResponseError, web
from aiohttp.test_utils import TestServer
from livekit.agents.llm import ChatContext, FunctionCall

import recruitvox_api
from brief import Brief

BRIEF = {
    "company": "Harbor",
    "role": "Backend Developer",
    "level": "senior",
    "job_description": "Own the order service.",
    "looking_for": ["Reliable services (must have)"],
    "questions": ["What failed?"],
    "candidate": "Alex Morgan",
    "cv": "Six services.",
}


@pytest.fixture
async def recruitvox(monkeypatch):
    """A stand-in for our API. `fail` is how many requests fail before one works."""
    state = SimpleNamespace(fail=0, received=[], keys=[])

    async def handle(request):
        state.keys.append(request.headers["Authorization"])
        if state.fail:
            state.fail -= 1
            return web.Response(status=503)
        if request.method == "GET":
            return web.json_response({"seconds": 90, "brief": BRIEF, "later": "ignored"})
        state.received.append((request.path, await request.json()))
        return web.Response(status=204)

    app = web.Application()
    app.router.add_route("*", "/{path:.*}", handle)
    server = TestServer(app)
    await server.start_server()
    monkeypatch.setenv("RECRUITVOX_API_URL", str(server.make_url("/")))
    monkeypatch.setenv("INTERVIEWER_KEY", "secret")
    monkeypatch.setattr(recruitvox_api, "RETRY_SECONDS", (0, 0))
    yield state
    await server.close()


async def test_fetches_the_brief_with_a_key(recruitvox):
    brief, seconds = await recruitvox_api.fetch_brief("abc")
    assert seconds == 90
    assert brief == Brief(
        **BRIEF
        | {"looking_for": ("Reliable services (must have)",), "questions": ("What failed?",)}
    )
    assert recruitvox.keys == ["Bearer secret"]


async def test_no_interview_without_a_brief(recruitvox):
    recruitvox.fail = 1
    with pytest.raises(ClientResponseError):
        await recruitvox_api.fetch_brief("abc")


def conversation() -> ChatContext:
    history = ChatContext()
    history.add_message(role="system", content="Secret instructions")
    history.add_message(role="assistant", content="Are you ready?", created_at=0)
    history.add_message(
        role="user", content="Yes.", created_at=9, metrics={"started_speaking_at": 5}
    )
    history.items.append(FunctionCall(call_id="1", name="end_interview", arguments="{}"))
    return history


async def test_hands_in_only_what_was_said_and_when(recruitvox):
    await recruitvox_api.send_transcript("abc", conversation())
    [(path, body)] = recruitvox.received
    assert path == "/api/interviewer/abc/transcript"
    assert body["turns"] == [
        {"speaker": "interviewer", "text": "Are you ready?", "at": "1970-01-01T00:00:00+00:00"},
        {"speaker": "candidate", "text": "Yes.", "at": "1970-01-01T00:00:05+00:00"},
    ]


async def test_tries_again_when_our_api_is_down(recruitvox):
    recruitvox.fail = 2
    await recruitvox_api.send_transcript("abc", conversation())
    assert len(recruitvox.received) == 1


async def test_gives_up_without_crashing(recruitvox, caplog):
    recruitvox.fail = 9
    await recruitvox_api.send_transcript("abc", conversation())
    assert recruitvox.received == []
    assert "transcript of interview abc is lost" in caplog.text
    assert "Are you ready" not in caplog.text  # private, so never in a log
