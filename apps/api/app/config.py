from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read from environment variables, then from .env.local in the project root."""

    model_config = SettingsConfigDict(env_file="../../.env.local", extra="ignore")

    # The default matches docker-compose.yml.
    database_url: str = "postgresql+psycopg://scanner:scanner@127.0.0.1:5432/scanner"

    livekit_url: str = ""
    livekit_api_key: str = ""
    livekit_api_secret: str = ""

    # What the interviewer shows to fetch briefs and hand in transcripts. Not made from the
    # LiveKit secret, because LiveKit can start the interviewer without giving it that one.
    interviewer_key: str = ""

    # Which copy of the interviewer takes the call. "local" is the one `npm run dev` starts,
    # so developing never picks up real interviews. Set it to "" in production.
    agent_deployment: str = "local"

    # Where uploaded files are kept. Never a folder that a web server shows to visitors.
    storage_dir: Path = Path("../../storage")

    # LiveKit Inference: many AI models behind one address, paid from the LiveKit credits.
    inference_url: str = "https://agent-gateway.livekit.cloud/v1"
    drafting_model: str = "openai/gpt-6.1-terra"

    # Companies choose a length per job. This caps it at 4 minutes to save credits while
    # developing. Set it to 3600 in production.
    max_interview_seconds: int = Field(default=240, ge=60, le=3600)


settings = Settings()
