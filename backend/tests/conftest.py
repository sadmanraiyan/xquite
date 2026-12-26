import os

# Tests wipe the database, so they only ever use their own one.
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://countonce:countonce@localhost:5432/countonce_test",
)
os.environ["JWT_SECRET"] = "test-only-secret-that-is-long-enough"
if not os.environ["DATABASE_URL"].endswith("_test"):
    raise RuntimeError("TEST_DATABASE_URL must point at a database ending in _test")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.rate_limit import reset  # noqa: E402


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    reset()
    with TestClient(app, base_url="http://testserver/api/") as test_client:
        yield test_client


@pytest.fixture
def login(client):
    """login("a@example.com") signs up, logs in and returns auth headers."""

    def _login(email: str = "sam@example.com") -> dict[str, str]:
        password = "a long test password"
        client.post("/auth/signup", json={"email": email, "password": password})
        reply = client.post("/auth/login", data={"username": email, "password": password})
        return {"Authorization": f"Bearer {reply.json()['access_token']}"}

    return _login


@pytest.fixture
def new_account(client):
    def _new(headers, kind="chequing") -> int:
        reply = client.post("/accounts", json={"name": kind, "kind": kind}, headers=headers)
        return reply.json()["id"]

    return _new


@pytest.fixture
def upload(client):
    def _upload(headers, account_id, text, csv_format="simple"):
        return client.post(
            f"/accounts/{account_id}/imports",
            headers=headers,
            files={"file": ("statement.csv", text)},
            data={"csv_format": csv_format},
        )

    return _upload
