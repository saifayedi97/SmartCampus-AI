import os

os.environ.setdefault("LLM_BASE_URL", "")
os.environ.setdefault("SMTP_HOST", "")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.ai.rag import ingest_all
from app.core.database import Base, get_db
from app.main import app
from app.seed import seed_database

ENGINE = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(bind=ENGINE, autoflush=False, autocommit=False)


def _override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="session", autouse=True)
def database():
    Base.metadata.create_all(bind=ENGINE)
    with TestingSessionLocal() as db:
        seed_database(db)
        ingest_all(db)
    app.dependency_overrides[get_db] = _override_get_db
    yield
    app.dependency_overrides.clear()


@pytest.fixture()
def db():
    with TestingSessionLocal() as session:
        yield session


@pytest.fixture(scope="session")
def client() -> TestClient:
    return TestClient(app)


def login(client: TestClient, email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture(scope="session")
def admin_headers(client):
    return login(client, "admin@smartcampus.tn", "Admin123!")


class Chat:
    def __init__(self, client: TestClient):
        self.client = client
        s = client.post("/api/v1/chat/sessions").json()
        self.cid = s["conversation_id"]
        self.headers = {"X-Session-Token": s["session_token"]}

    def say(self, text: str) -> dict:
        res = self.client.post("/api/v1/chat/messages", json={"conversation_id": self.cid, "text": text}, headers=self.headers)
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["action"] != "error", body
        return body


@pytest.fixture()
def chat(client):
    return Chat(client)
