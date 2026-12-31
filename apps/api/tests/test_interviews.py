import json

import pytest
from fastapi.testclient import TestClient
from livekit import api

from app.config import settings
from app.main import app

client = TestClient(app)
SECRET = "test-secret-that-is-long-enough-to-sign-with"


@pytest.fixture
def livekit_settings(monkeypatch):
    monkeypatch.setattr(settings, "livekit_url", "wss://example.livekit.cloud")
    monkeypatch.setattr(settings, "livekit_api_key", "test-key")
    monkeypatch.setattr(settings, "livekit_api_secret", SECRET)
    monkeypatch.setattr(settings, "interview_seconds", 240)
    monkeypatch.setattr(settings, "agent_deployment", "local")


def join(**kwargs):
    response = client.post("/api/interviews", **kwargs)
    assert response.status_code == 201
    return api.TokenVerifier("test-key", SECRET).verify(response.json()["participant_token"])


@pytest.mark.usefixtures("livekit_settings")
def test_pass_allows_only_joining_one_room_with_camera_and_microphone():
    claims = join()
    assert claims.video.room_join is True
    assert claims.video.room.startswith("interview-")
    assert set(claims.video.can_publish_sources) == {"camera", "microphone"}
    assert not claims.video.room_admin
    assert not claims.video.room_create
    assert not claims.video.room_record


@pytest.mark.usefixtures("livekit_settings")
def test_pass_brings_in_our_interviewer_with_the_time_limit():
    [agent] = join().room_config.agents
    assert agent.agent_name == "scanner-interviewer"
    assert agent.deployment == "local"
    assert json.loads(agent.metadata) == {"interview_seconds": 240}


@pytest.mark.usefixtures("livekit_settings")
def test_every_interview_gets_its_own_room():
    first, second = join(), join()
    assert first.video.room != second.video.room
    assert first.identity != second.identity


@pytest.mark.usefixtures("livekit_settings")
def test_candidate_cannot_choose_the_room_or_time_limit():
    claims = join(json={"room_name": "someone-elses-room", "interview_seconds": 99999})
    assert claims.video.room != "someone-elses-room"
    assert json.loads(claims.room_config.agents[0].metadata)["interview_seconds"] == 240


def test_missing_livekit_keys_give_a_clear_error(monkeypatch):
    monkeypatch.setattr(settings, "livekit_api_secret", "")
    response = client.post("/api/interviews")
    assert response.status_code == 503
    assert response.json() == {"detail": "LiveKit is not configured"}
