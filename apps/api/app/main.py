import logging
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import (
    accounts,
    candidates,
    interview_link,
    interviewer,
    interviews,
    jobs,
    questions,
    team,
)
from app.db import get_db
from app.security import same_origin

logger = logging.getLogger(__name__)

app = FastAPI(title="RecruitVox API", dependencies=[Depends(same_origin)])
for module in (
    accounts,
    team,
    jobs,
    candidates,
    questions,
    interviews,
    interview_link,
    interviewer,
):
    app.include_router(module.router)


@app.get("/api/health")
def health() -> dict[str, str]:
    """The process is running."""
    return {"status": "ok"}


@app.get("/api/health/ready")
def ready(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    """The process can serve requests, which means it can reach the database."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        logger.exception("Database check failed")
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ok", "database": "ok"}
