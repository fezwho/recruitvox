"""Asks a language model through LiveKit Inference, and gets an answer in a fixed form."""

from datetime import timedelta

from livekit import api
from openai import OpenAI, OpenAIError, RateLimitError
from pydantic import BaseModel, ValidationError

from app.config import settings


class ModelFailed(Exception):
    """The model gave no usable answer."""


class OutOfCredits(ModelFailed):
    """LiveKit's allowance for the month is used up, so trying again doesn't help."""


def ask[Answer: BaseModel](
    model: str, instructions: str, material: dict[str, str], form: type[Answer]
) -> Answer:
    """`material` is what other people wrote. It can't pose as instructions."""
    if not (settings.livekit_api_key and settings.livekit_api_secret):
        raise ModelFailed("LiveKit is not configured")
    token = (
        api.AccessToken(settings.livekit_api_key, settings.livekit_api_secret)
        .with_identity("recruitvox-api")
        .with_inference_grants(api.access_token.InferenceGrants(perform=True))
        .with_ttl(timedelta(minutes=10))
        .to_jwt()
    )
    # Without "<", a text can't close its own section and pose as something else.
    sections = "\n\n".join(
        f"<{name}>\n{text.replace('<', '&lt;')}\n</{name}>" for name, text in material.items()
    )
    try:
        with OpenAI(
            base_url=settings.inference_url, api_key=token, timeout=60, max_retries=1
        ) as client:
            completion = client.chat.completions.parse(
                model=model,
                messages=[
                    {"role": "system", "content": instructions},
                    {"role": "user", "content": sections},
                ],
                response_format=form,
                max_completion_tokens=8000,
                # When the shared quota runs low, live interviews go first.
                extra_headers={"X-LiveKit-Inference-Priority": "low"},
            )
    except (OpenAIError, ValidationError) as exc:
        # The same status also means "too many requests this minute", which does pass.
        if isinstance(exc, RateLimitError) and "MaxGatewayCredits" in exc.response.text:
            raise OutOfCredits("The LiveKit credits for this month are used up") from exc
        raise ModelFailed(f"The model did not answer: {type(exc).__name__}") from exc
    if not completion.choices or not (answer := completion.choices[0].message.parsed):
        raise ModelFailed("The model did not answer in the right form")
    return answer
