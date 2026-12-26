from datetime import date
from decimal import Decimal

import pytest

HEADER = "Date,Description,Amount\n"
TODAY = "2026-12-10"


@pytest.fixture
def me(login):
    return login()


@pytest.fixture
def goals(client, me):
    return lambda: client.get("/goals", headers=me).json()


@pytest.fixture
def add(client, me):
    def _add(headers=me, **changes):
        body = {"name": "Trip", "target": "1000", "saved": "300", "today": TODAY} | changes
        return client.post("/goals", json=body, headers=headers)

    return _add


def saved(goals) -> Decimal:
    return Decimal(goals()[0]["saved"])


def test_a_goal_follows_its_account_without_counting_twice(me, goals, add, new_account, upload):
    account = new_account(me, "savings")
    assert add(account_id=account).status_code == 201
    # The 9th and 10th were already in the balance the user typed.
    text = HEADER + "2026-12-09,IN,50\n2026-12-10,IN,70\n2026-12-11,IN,200\n2026-12-12,OUT,-25.50\n"
    upload(me, account, text)
    assert saved(goals) == Decimal("474.50")
    upload(me, account, text)  # the same file again changes nothing
    assert saved(goals) == Decimal("474.50")


def test_renaming_keeps_counting_but_a_new_amount_starts_again(
    client, me, goals, add, new_account, upload
):
    account = new_account(me, "savings")
    goal = add(account_id=account).json()["id"]
    upload(me, account, HEADER + "2026-12-11,IN,200\n")

    def edit(amount, name):
        body = {"name": name, "target": "1000", "saved": amount, "today": "2026-12-20"}
        reply = client.put(f"/goals/{goal}", json=body | {"account_id": account}, headers=me)
        assert reply.status_code == 204

    edit("500.00", "Japan")
    upload(me, account, HEADER + "2026-12-15,IN,10\n")
    assert (goals()[0]["name"], saved(goals)) == ("Japan", Decimal("510"))
    edit("800", "Japan")
    upload(me, account, HEADER + "2026-12-16,IN,10\n2026-12-21,IN,1\n")
    assert saved(goals) == Decimal("801")


def test_adding_and_taking_out_money_by_hand(client, me, goals, add):
    goal = add().json()["id"]

    def money(amount):
        return client.post(f"/goals/{goal}/money", json={"amount": amount}, headers=me).status_code

    assert [money("50.25"), money("-100"), money("-999")] == [204, 204, 422]
    assert saved(goals) == Decimal("250.25")


def test_removing_the_account_keeps_the_amount(client, me, goals, add, new_account, upload):
    account = new_account(me, "savings")
    add(account_id=account)
    upload(me, account, HEADER + "2026-12-11,IN,200\n")
    assert client.delete(f"/accounts/{account}", headers=me).status_code == 204
    assert (saved(goals), goals()[0]["account_id"]) == (Decimal("500"), None)


def test_what_a_goal_can_follow(client, me, login, add, new_account):
    savings, card = new_account(me, "savings"), new_account(me, "credit_card")
    goal = add(account_id=savings).json()["id"]
    assert add(account_id=savings).status_code == 409  # one goal per account
    assert add(account_id=card).status_code == 422
    assert client.post(f"/goals/{goal}/money", json={"amount": "5"}, headers=me).status_code == 409
    other = login("other@example.com")
    assert add(headers=other, account_id=savings).status_code == 404
    assert client.get("/goals", headers=other).json() == []
    assert client.delete(f"/goals/{goal}", headers=other).status_code == 404
    assert client.delete(f"/goals/{goal}", headers=me).status_code == 204


@pytest.mark.parametrize(
    "bad", [{"target": "0"}, {"saved": "-1"}, {"target": "1.234"}, {"name": " "}]
)
def test_bad_goals_are_refused(add, bad):
    assert add(**bad).status_code == 422


def test_the_demo_has_goals(client):
    token = client.post("/auth/demo").json()["access_token"]
    trip, laptop = client.get("/goals", headers={"Authorization": f"Bearer {token}"}).json()
    assert trip["account_name"] == "CIBC savings"
    assert Decimal("640") < Decimal(trip["saved"]) < Decimal(trip["target"])
    assert date.fromisoformat(trip["target_date"]) > date.today()
    assert laptop["saved"] == "450.00"
