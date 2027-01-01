import httpx2
import pytest
from openai import RateLimitError
from pydantic import BaseModel

from app import model, questions


class Answer(BaseModel):
    text: str


def refused(monkeypatch, body: str) -> None:
    """LiveKit answers every request with this refusal."""
    response = httpx2.Response(429, text=body, request=httpx2.Request("POST", "http://model"))

    def refuse(*args, **kwargs):
        raise RateLimitError("Error code: 429", response=response, body=body)

    monkeypatch.setattr("openai.resources.chat.completions.Completions.parse", refuse)
    monkeypatch.setattr(model.settings, "livekit_api_key", "key")
    monkeypatch.setattr(model.settings, "livekit_api_secret", "secret" * 8)


def test_used_up_credits_are_told_apart_from_a_busy_minute(monkeypatch):
    refused(monkeypatch, "LLM token credit quota exceeded, category: MaxGatewayCredits")
    with pytest.raises(model.OutOfCredits):
        model.ask("some/model", "Answer.", {}, Answer)
    refused(monkeypatch, "Too many requests, category: MaxTokensPerMinute")
    with pytest.raises(model.ModelFailed) as busy:
        model.ask("some/model", "Answer.", {}, Answer)
    assert not isinstance(busy.value, model.OutOfCredits)


def test_the_company_reads_that_the_credits_are_used_up():
    def draft():
        raise model.OutOfCredits("Used up")

    with pytest.raises(questions.HTTPException) as error:
        questions._ask(draft)
    assert "credits for this month are used up" in error.value.detail
