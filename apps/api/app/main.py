import logging
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import get_db
from app.interviews import router as interviews_router

logger = logging.getLogger(__name__)

app = FastAPI(title="The Scanner API")
app.include_router(interviews_router)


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
