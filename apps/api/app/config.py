from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read from environment variables, then from .env.local in the project root."""

    model_config = SettingsConfigDict(env_file="../../.env.local", extra="ignore")

    # The default matches docker-compose.yml.
    database_url: str = "postgresql+psycopg://recruitvox:recruitvox@127.0.0.1:5432/recruitvox"

    livekit_url: str = ""
    livekit_api_key: str = ""
    livekit_api_secret: str = ""

    # What the interviewer shows to fetch briefs and hand in transcripts. Not made from the
    # LiveKit secret, because LiveKit can start the interviewer without giving it that one.
    interviewer_key: str = ""

    # Which copy of the interviewer takes the call. "local" is the one `npm run dev` starts,
    # so developing never picks up real interviews. Set it to "" in production.
    agent_deployment: str = "local"

    # The address that links in emails open. Never taken from a request, because a visitor could
    # fake that and make RecruitVox send people to another website.
    website_url: str = "http://localhost:5173"

    # The mail server. The default is Mailpit from docker-compose.yml, which delivers nothing.
    smtp_host: str = "127.0.0.1"
    smtp_port: int = 1025
    smtp_username: str = ""
    smtp_password: str = ""
    mail_from: str = ""  # the username when empty

    # Where uploaded files are kept. Never a folder that a web server shows to visitors.
    storage_dir: Path = Path("../../storage")

    # LiveKit Inference: many AI models behind one address, paid from the LiveKit credits.
    inference_url: str = "https://agent-gateway.livekit.cloud/v1"
    drafting_model: str = "openai/gpt-6.1-terra"
    # Costs more than the one above, but gives the same answers the same scores every time.
    scoring_model: str = "openai/gpt-6.2-sol"

    # Companies choose a length per job. Lower this to squeeze every interview into less time, for
    # example to save credits. The default leaves room for 60 minutes plus half of that extra.
    max_interview_seconds: int = Field(default=5400, ge=60, le=5400)


settings = Settings()
