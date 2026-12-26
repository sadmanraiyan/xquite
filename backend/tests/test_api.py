import logging
import re

import pytest
from sqlalchemy import func, select

from app.config import Settings, settings
from app.db import SessionLocal
from app.main import app, drop_query
from app.models import Account, Import, Transaction, User

CSV = "Date,Description,Amount\n2026-12-01,COFFEE,-3.00\n"


def test_login_rejects_wrong_password_and_unknown_email(client, login):
    login("sam@example.com")
    for email in ("sam@example.com", "nobody@example.com"):
        reply = client.post("/auth/login", data={"username": email, "password": "wrong"})
        assert reply.status_code == 401


def test_same_email_cannot_sign_up_twice(client):
    body = {"email": "sam@example.com", "password": "a long test password"}
    assert client.post("/auth/signup", json=body).status_code == 201
    body["email"] = "SAM@example.com"
    assert client.post("/auth/signup", json=body).status_code == 409


def test_data_needs_a_valid_login(client):
    assert client.get("/transactions").status_code == 401
    bad = {"Authorization": "Bearer nonsense"}
    assert client.get("/transactions", headers=bad).status_code == 401


def test_users_cannot_touch_each_others_accounts(client, login, new_account, upload):
    sam, alex = login("sam@example.com"), login("alex@example.com")
    sams_account = new_account(sam)
    upload(sam, sams_account, CSV)

    assert upload(alex, sams_account, CSV).status_code == 404
    assert client.get("/accounts", headers=alex).json() == []
    reply = client.get(f"/transactions?account_id={sams_account}", headers=alex)
    assert reply.json()["items"] == []


def test_deleting_my_account_removes_everything_of_mine_only(client, login, new_account, upload):
    sam, alex = login("sam@example.com"), login("alex@example.com")
    for headers in (sam, alex):
        upload(headers, new_account(headers), CSV)

    assert client.delete("/me", headers=sam).status_code == 204
    assert client.get("/accounts", headers=sam).status_code == 401
    with SessionLocal() as db:
        for table in (User, Account, Import, Transaction):
            assert db.scalar(select(func.count()).select_from(table)) == 1


PUBLIC = {
    "/api/health",
    "/api/config",
    "/api/categories",
    "/api/auth/signup",
    "/api/auth/login",
    "/api/auth/demo",
}


def every_endpoint() -> set[tuple[str, str]]:
    return {(m, path) for path, ways in app.openapi()["paths"].items() for m in ways}


def test_every_endpoint_needs_a_login(client):
    for method, path in every_endpoint():
        if path not in PUBLIC:
            reply = client.request(method, "http://testserver" + re.sub(r"{\w+}", "1", path))
            assert reply.status_code == 401, (method, path)


def test_every_endpoint_with_an_id_checks_the_owner(client, login, new_account, upload):
    """New endpoints have to be added here, or this fails."""
    sam, alex = login("sam@example.com"), login("alex@example.com")
    account = new_account(sam)
    upload(sam, account, CSV)
    txn = client.get("/transactions", headers=sam).json()["items"][0]["id"]
    category = {"category": "fun", "apply_to_similar": True}
    client.patch(f"/transactions/{txn}/category", json=category, headers=sam)
    goal_body = {"name": "Trip", "target": "10", "saved": "1", "today": "2026-12-01"}
    ids = {
        "account_id": account,
        "txn_id": txn,
        "import_id": client.get("/imports", headers=sam).json()[0]["id"],
        "rule_id": client.get("/rules", headers=sam).json()[0]["id"],
        "goal_id": client.post("/goals", json=goal_body, headers=sam).json()["id"],
    }
    file = {"files": {"file": ("a.csv", CSV)}, "data": {"csv_format": "simple"}}
    calls = {
        ("delete", "/api/accounts/{account_id}"): {},
        ("post", "/api/accounts/{account_id}/imports"): file,
        ("delete", "/api/imports/{import_id}"): {},
        ("patch", "/api/transactions/{txn_id}/category"): {"json": category},
        ("put", "/api/transactions/{txn_id}/answer"): {"json": {"treat_as": "moved"}},
        ("get", "/api/transactions/{txn_id}/match"): {},
        ("delete", "/api/rules/{rule_id}"): {},
        ("put", "/api/goals/{goal_id}"): {"json": goal_body},
        ("post", "/api/goals/{goal_id}/money"): {"json": {"amount": "5"}},
        ("delete", "/api/goals/{goal_id}"): {},
    }
    assert set(calls) == {(m, path) for m, path in every_endpoint() if "{" in path}
    for (method, path), extra in calls.items():
        url = "http://testserver" + path.format(**ids)
        assert client.request(method, url, headers=alex, **extra).status_code == 404, path


def test_searches_stay_out_of_the_server_log():
    path = "/api/transactions?search=secret"
    args = ("1.2.3.4:5", "GET", path, "1.1", 200)
    record = logging.LogRecord("uvicorn.access", 20, "", 0, '%s - "%s %s HTTP/%s" %d', args, None)
    assert drop_query(record)
    assert "secret" not in record.getMessage()


def test_the_public_demo_has_no_sign_ups(client, monkeypatch):
    assert client.get("/config").json() == {"public_demo": False}
    monkeypatch.setattr(settings, "public_demo", True)
    assert client.get("/config").json() == {"public_demo": True}
    body = {"email": "sam@example.com", "password": "a long test password"}
    assert client.post("/auth/signup", json=body).status_code == 403
    assert client.post("/auth/demo").status_code == 201


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_database_links_from_any_host_work(scheme):
    made = Settings(database_url=f"{scheme}://a:b@host/db?sslmode=require", jwt_secret="x" * 32)
    assert made.database_url == "postgresql+psycopg://a:b@host/db?sslmode=require"
