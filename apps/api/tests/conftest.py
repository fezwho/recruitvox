import os
import re
import smtplib

# Databases of their own, so that tests never touch development data. Set before the app loads.
# Tests run in several processes at once, and each gets one.
TEST_DATABASE = f"recruitvox_test_{os.environ.get('PYTEST_XDIST_WORKER', 'alone')}"
SERVER = "postgresql+psycopg://recruitvox:recruitvox@127.0.0.1:5432"
os.environ["DATABASE_URL"] = f"{SERVER}/{TEST_DATABASE}"

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.config import settings  # noqa: E402
from app.db import engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.model import ModelFailed  # noqa: E402

PASSWORD = "correct horse battery"


@pytest.fixture(scope="session")
def migrated_database():
    """Built from scratch by the real migrations, so they are tested too."""
    server = create_engine(f"{SERVER}/recruitvox", isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        connection.execute(text(f"DROP DATABASE IF EXISTS {TEST_DATABASE} WITH (FORCE)"))
        connection.execute(text(f"CREATE DATABASE {TEST_DATABASE}"))
    server.dispose()
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture
def db(migrated_database, monkeypatch):
    """Everything a test writes is undone afterwards, even what the app commits."""
    with engine.connect() as connection:
        transaction = connection.begin()

        def new_session() -> Session:
            return Session(connection, join_transaction_mode="create_savepoint")

        def one_per_request():
            with new_session() as session:
                yield session

        app.dependency_overrides[get_db] = one_per_request
        monkeypatch.setattr("app.reports.SessionLocal", new_session)
        with new_session() as session:
            yield session
        app.dependency_overrides.clear()
        transaction.rollback()


@pytest.fixture(autouse=True)
def files(tmp_path, monkeypatch):
    """Uploads go to a temporary folder."""
    monkeypatch.setattr(settings, "storage_dir", tmp_path)
    return lambda: [path for path in tmp_path.rglob("*") if path.is_file()]


@pytest.fixture(autouse=True)
def scoring(monkeypatch):
    """Finished interviews are scored on their own. Tests must never pay for that."""

    def not_now(brief, turns):
        raise ModelFailed("Tests don't ask the model")

    monkeypatch.setattr("app.reports.write_report", not_now)


class FakeMailServer:
    """Stands in for smtplib.SMTP, so that tests never send anything."""

    def __init__(self):
        self.messages = []
        self.steps = []
        self.broken = None

    def __call__(self, host, port, timeout):
        if self.broken:
            raise self.broken
        self.steps.append(f"{host}:{port}")
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def starttls(self, context):
        self.steps.append("encrypted" if context.check_hostname else "not checked")

    def login(self, username, password):
        self.steps.append(f"{username} {password}")

    def send_message(self, message):
        self.messages.append(message)


@pytest.fixture(autouse=True)
def mailbox(monkeypatch):
    server = FakeMailServer()
    monkeypatch.setattr("smtplib.SMTP", server)
    # Whatever .env.local says, tests start with the settings of a new developer.
    monkeypatch.setattr(settings, "smtp_host", "127.0.0.1")
    monkeypatch.setattr(settings, "smtp_port", 1025)
    monkeypatch.setattr(settings, "smtp_username", "")
    monkeypatch.setattr(settings, "smtp_password", "")
    monkeypatch.setattr(settings, "mail_from", "")
    monkeypatch.setattr(settings, "website_url", "https://recruitvox.test")
    return server


def browser() -> TestClient:
    """A separate visitor with their own cookies."""
    return TestClient(app, base_url="https://testserver")


def sign_up(company: str, email: str) -> TestClient:
    client = browser()
    response = client.post(
        "/api/signup",
        json={"company_name": company, "name": "Owner", "email": email, "password": PASSWORD},
    )
    assert response.status_code == 201, response.text
    assert client.post("/api/confirm", json={"code": emailed_code()}).status_code == 204
    return client


def emailed_code() -> str:
    """Takes the newest email, a code, out of the fake mail server."""
    return re.match(r"\d{6}", smtplib.SMTP.messages.pop()["Subject"])[0]


def add_teammate(owner: TestClient, role: str, email: str) -> TestClient:
    invite = owner.post("/api/invites", json={"email": email, "role": role})
    assert invite.status_code == 201, invite.text
    client = browser()
    joined = client.post(
        "/api/join", json={"token": invite.json()["token"], "name": role, "password": PASSWORD}
    )
    assert joined.status_code == 201, joined.text
    return client


@pytest.fixture
def owner(db):
    return sign_up("Harbor", "owner@harbor.com")


@pytest.fixture
def recruiter(owner):
    return add_teammate(owner, "recruiter", "recruiter@harbor.com")


@pytest.fixture
def viewer(owner):
    return add_teammate(owner, "viewer", "viewer@harbor.com")


@pytest.fixture
def stranger(db):
    """The owner of a different company."""
    return sign_up("Rival", "owner@rival.com")
