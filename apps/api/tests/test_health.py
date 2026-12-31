from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db import get_db
from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_with_real_database(db):
    response = client.get("/api/health/ready")
    assert response.status_code == 200
    assert response.json()["database"] == "ok"


def test_ready_reports_503_when_database_is_down():
    # Nothing listens on port 1, so connecting fails.
    dead_engine = create_engine(
        "postgresql+psycopg://u:p@127.0.0.1:1/none", connect_args={"connect_timeout": 2}
    )

    def dead_db():
        with Session(dead_engine) as session:
            yield session

    app.dependency_overrides[get_db] = dead_db
    try:
        response = client.get("/api/health/ready")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}


def test_migrations_match_the_models(migrated_database):
    command.check(Config("alembic.ini"))  # fails when a model changed without a migration
