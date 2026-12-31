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

    # Which copy of the interviewer takes the call. "local" is the one `npm run dev` starts,
    # so developing never picks up real interviews. Set it to "" in production.
    agent_deployment: str = "local"

    # Kept short during development. Companies will choose this per job later.
    interview_seconds: int = Field(default=240, ge=60, le=3600)


settings = Settings()
