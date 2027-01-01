"""Talks to our own API: fetches the brief before the call and hands in the transcript after it."""

import asyncio
import logging
import os
from dataclasses import fields
from datetime import UTC, datetime

import aiohttp
from livekit.agents.llm import ChatContext

from brief import Brief

logger = logging.getLogger(__name__)

SPEAKERS = {"assistant": "interviewer", "user": "candidate"}
RETRY_SECONDS = (1, 5, 15, 30)


async def fetch_brief(interview_id: str) -> tuple[Brief, int]:
    """The brief, and the length of the interview in seconds."""
    async with _client(timeout=10) as client, client.get(_path(interview_id)) as response:
        response.raise_for_status()
        assignment = await response.json()
    received = assignment["brief"]
    brief = {field.name: received[field.name] for field in fields(Brief)}
    return Brief(
        **{name: tuple(v) if isinstance(v, list) else v for name, v in brief.items()}
    ), assignment["seconds"]


async def send_transcript(interview_id: str, history: ChatContext) -> None:
    """Tries for about a minute, because the transcript exists nowhere else."""
    body = {"turns": to_turns(history)}
    for wait in (*RETRY_SECONDS, None):
        try:
            async with (
                _client(timeout=30) as client,
                client.post(f"{_path(interview_id)}/transcript", json=body) as response,
            ):
                response.raise_for_status()
                return
        except (aiohttp.ClientError, TimeoutError) as error:
            if wait is None:
                logger.exception("The transcript of interview %s is lost", interview_id)
                return
            logger.warning("Could not hand in the transcript, trying again: %s", error)
            await asyncio.sleep(wait)


def to_turns(history: ChatContext) -> list[dict[str, str]]:
    """What was said, by whom and when. Leaves out instructions and tool calls."""
    return [
        {
            "speaker": SPEAKERS[item.role],
            "text": item.text_content,
            "at": datetime.fromtimestamp(
                item.metrics.get("started_speaking_at") or item.created_at, UTC
            ).isoformat(),
        }
        for item in history.items
        if item.type == "message" and item.role in SPEAKERS and item.text_content
    ]


def _path(interview_id: str) -> str:
    return f"/api/interviewer/{interview_id}"


def _client(timeout: float) -> aiohttp.ClientSession:
    return aiohttp.ClientSession(
        os.environ.get("RECRUITVOX_API_URL", "http://127.0.0.1:8000"),
        headers={"Authorization": f"Bearer {os.environ['INTERVIEWER_KEY']}"},
        timeout=aiohttp.ClientTimeout(total=timeout),
    )
