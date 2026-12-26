"""The matcher, the totals and the user's answers working together."""

from datetime import date
from decimal import Decimal

import pytest

from app.services.categories import guess_category, merchant_key
from app.services.recurring import Charge, find_recurring

HEADER = "Date,Description,Amount\n"
CHEQUING = HEADER + (
    "2026-12-03,GROCERY,-100.00\n2026-12-10,CARD PAYMENT,-500.00\n2026-12-11,PAYROLL,900.00\n"
)
CARD = HEADER + (
    "2026-12-04,NOODLE HOUSE,-50.00\n2026-12-11,PAYMENT THANK YOU,500.00\n"
    "2026-12-12,SHOE STORE,-80.00\n2026-12-14,SHOE STORE,30.00\n"
)


@pytest.fixture
def me(login):
    return login()


@pytest.fixture
def get(client, me):
    return lambda path: client.get(path, headers=me).json()


def money(summary) -> dict[str, Decimal]:
    keys = ("all_out", "moved", "elsewhere", "waiting", "refunds", "spent", "income")
    values = {key: Decimal(summary[key]) for key in keys}
    assert values["all_out"] == (
        values["moved"]
        + values["elsewhere"]
        + values["waiting"]
        + values["refunds"]
        + values["spent"]
    )
    assert sum(Decimal(c["amount"]) for c in summary["categories"]) == values["spent"]
    return {key: int(value) for key, value in values.items()}


def find(get, name):
    return next(t for t in get("/transactions?limit=200")["items"] if t["name"] == name)


def test_a_card_payment_is_only_counted_once(me, get, new_account, upload):
    upload(me, new_account(me), CHEQUING)
    # Before the card is uploaded we don't know what the $500 was, so we say so.
    assert money(get("/summary")) == {
        "all_out": 600, "moved": 0, "elsewhere": 0, "waiting": 500,
        "refunds": 0, "spent": 100, "income": 900,
    }  # fmt: skip
    assert get("/review")[0]["candidates"] == []

    upload(me, new_account(me, "credit_card"), CARD)
    assert money(get("/summary")) == {
        "all_out": 730, "moved": 500, "elsewhere": 0, "waiting": 0,
        "refunds": 30, "spent": 200, "income": 900,
    }  # fmt: skip
    assert get("/review") == []
    assert find(get, "CARD PAYMENT")["pair_account"] == "credit_card"


def test_undo_then_confirm_a_transfer(client, me, get, new_account, upload):
    upload(me, new_account(me), CHEQUING)
    upload(me, new_account(me, "credit_card"), CARD)
    payment = find(get, "CARD PAYMENT")
    pair = {"outflow_id": payment["id"], "inflow_id": payment["pair_id"]}

    assert client.post("/transfers/undo", json=pair, headers=me).status_code == 204
    assert money(get("/summary"))["waiting"] == 500
    question = get("/review")[0]
    assert [c["id"] for c in question["candidates"]] == [pair["inflow_id"]]

    assert client.post("/transfers/confirm", json=pair, headers=me).status_code == 204
    assert money(get("/summary"))["moved"] == 500
    # A confirmed transfer survives later uploads.
    upload(me, new_account(me, "savings"), HEADER + "2026-12-10,TRANSFER IN,500.00\n")
    assert find(get, "CARD PAYMENT")["pair_id"] == pair["inflow_id"]


def test_choosing_between_two_deposits(client, me, get, new_account, upload):
    upload(me, new_account(me), HEADER + "2026-12-10,TRANSFER OUT,-150.00\n")
    for kind in ("savings", "credit_card"):
        upload(me, new_account(me, kind), HEADER + "2026-12-10,TRANSFER IN,150.00\n")
    (question,) = get("/review")  # the savings deposit doesn't ask a second time
    assert get("/summary")["review_count"] == 1
    assert len(question["candidates"]) == 2
    choice = next(c for c in question["candidates"] if c["account_name"] == "savings")
    other = next(c for c in question["candidates"] if c["account_name"] == "credit_card")
    pair = {"outflow_id": question["transaction"]["id"], "inflow_id": choice["id"]}
    client.post("/transfers/confirm", json=pair, headers=me)
    assert get("/review") == []

    # Undo asks again with both options. It doesn't quietly pick the other one.
    client.post("/transfers/undo", json=pair, headers=me)
    (again,) = get("/review")
    assert {c["id"] for c in again["candidates"]} == {choice["id"], other["id"]}


def test_answering_once_for_every_similar_payment(client, me, get, new_account, upload):
    account = new_account(me)
    sent = "".join(f"2026-{m:02}-01,E TRANSFER SAM,-850.00\n" for m in (10, 11))
    upload(me, account, HEADER + sent)
    question = get("/review")[0]
    assert question["similar"] == 1
    url = f"/transactions/{question['transaction']['id']}/answer"
    client.put(url, json={"treat_as": "counted", "apply_to_similar": True}, headers=me)
    assert get("/review") == []
    upload(me, account, HEADER + "2026-12-01,E TRANSFER SAM,-850.00\n")
    assert get("/review") == []
    assert money(get("/summary?month=2026-12"))["spent"] == 850

    client.put(url, json={"treat_as": None}, headers=me)
    assert len(get("/review")) == 3


def test_rent_and_bills_are_spending_without_asking(me, get, new_account, upload):
    rows = "2026-12-01,E TRANSFER RENT,-850.00\n2026-12-02,HYDRO BILL PAYMENT,-80.00\n"
    upload(me, new_account(me), HEADER + rows)
    upload(me, new_account(me, "savings"), HEADER + "2026-12-02,E TRANSFER FROM ALEX,80.00\n")
    assert money(get("/summary"))["spent"] == 930
    # Alex's money is still a question, but it no longer hides the bill.
    (question,) = get("/review")
    assert question["transaction"]["name"] == "E TRANSFER FROM ALEX"
    assert question["remember"] is True


def test_dinner_is_not_a_transfer_when_a_friend_pays_you_back(me, get, new_account, upload):
    upload(me, new_account(me, "credit_card"), HEADER + "2026-12-06,NOODLE HOUSE,-31.40\n")
    upload(me, new_account(me), HEADER + "2026-12-08,E TRANSFER FROM ALEX,31.40\n")
    assert money(get("/summary"))["spent"] == 31
    (question,) = get("/review")
    assert question["transaction"]["name"] == "E TRANSFER FROM ALEX"


def test_a_store_credit_card_is_not_a_bill(me, get, new_account, upload):
    upload(me, new_account(me), HEADER + "2026-12-01,ROGERS BANK PAYMENT,-100.00\n")
    assert money(get("/summary"))["waiting"] == 100


def test_confirming_an_e_transfer_once_covers_next_month(client, me, get, new_account, upload):
    chequing, savings = new_account(me), new_account(me, "savings")

    def move(month):
        upload(me, chequing, HEADER + f"2026-{month}-10,E TRANSFER TO ME,-200.00\n")
        upload(me, savings, HEADER + f"2026-{month}-10,E TRANSFER RECEIVED,200.00\n")

    move(11)
    (question,) = get("/review")
    pair = {
        "outflow_id": question["transaction"]["id"],
        "inflow_id": question["candidates"][0]["id"],
    }
    client.post("/transfers/confirm", json=pair, headers=me)
    move(12)
    assert get("/review") == []
    assert money(get("/summary?month=2026-12"))["moved"] == 200


def test_an_unfinished_month_is_compared_fairly(me, get, new_account, upload):
    account = new_account(me)
    november = "2026-11-01,FOOD,-10.00\n2026-11-05,FOOD,-20.00\n2026-11-25,FOOD,-500.00\n"
    upload(me, account, HEADER + november + "2026-12-05,FOOD,-40.00\n")
    comparison = get("/summary?month=2026-12")["comparison"]
    assert (Decimal(comparison["spent"]), comparison["through_day"]) == (30, 5)
    assert get("/summary?month=2026-11")["comparison"] is None  # nothing before it
    assert [Decimal(m["spent"]) for m in get("/summary")["trend"]] == [530, 40]


def test_moved_answer_leaves_the_totals(client, me, get, new_account, upload):
    upload(me, new_account(me), CHEQUING)
    url = f"/transactions/{find(get, 'CARD PAYMENT')['id']}/answer"
    client.put(url, json={"treat_as": "moved"}, headers=me)
    totals = money(get("/summary"))
    # Kept apart from real matches, because we never saw where it landed.
    assert (totals["moved"], totals["elsewhere"]) == (0, 500)


def test_uploading_the_card_corrects_the_total(me, get, new_account, upload):
    """The whole idea of the app, from two files to one honest number."""
    first = upload(me, new_account(me), CHEQUING).json()
    assert (first["matched"], money(get("/summary"))["spent"]) == (0, 100)
    second = upload(me, new_account(me, "credit_card"), CARD).json()
    assert (second["matched"], Decimal(second["matched_amount"])) == (1, 500)
    totals = money(get("/summary"))
    # Groceries 100, noodles 50 and shoes 80, less the 30 refund. Not 700.
    assert (totals["spent"], totals["waiting"], totals["moved"]) == (200, 0, 500)


def test_a_match_says_why(client, me, get, new_account, upload):
    upload(me, new_account(me), CHEQUING)
    upload(me, new_account(me, "credit_card"), CARD)
    payment = find(get, "CARD PAYMENT")
    pair = {"outflow_id": payment["id"], "inflow_id": payment["pair_id"]}
    for txn_id in pair.values():  # the same answer from either side
        why = get(f"/transactions/{txn_id}/match")
        assert (why["reason"], why["days_apart"]) == ("wording", 1)
        assert (why["outflow"]["id"], why["inflow"]["id"]) == tuple(pair.values())
    client.post("/transfers/confirm", json=pair, headers=me)
    assert get(f"/transactions/{payment['id']}/match")["reason"] == "you"
    grocery = find(get, "GROCERY")["id"]
    assert client.get(f"/transactions/{grocery}/match", headers=me).status_code == 404


def test_saved_answers_can_be_seen_and_removed(client, me, get, new_account, upload):
    rows = "2026-10-01,E TRANSFER SAM,-10\n2026-11-01,E TRANSFER SAM,-10\n"
    upload(me, new_account(me), HEADER + rows + "2026-11-02,E TRANSFER SAMIRA,-10\n")
    sam = next(q for q in get("/review") if q["similar"] == 1)["transaction"]
    body = {"treat_as": "counted", "apply_to_similar": True}
    client.put(f"/transactions/{sam['id']}/answer", json=body, headers=me)
    # Only the exact same name is answered. Samira still gets her own question.
    assert [q["transaction"]["name"] for q in get("/review")] == ["E TRANSFER SAMIRA"]
    (rule,) = get("/rules")
    assert (rule["merchant"], rule["treat_as"]) == ("E TRANSFER SAM", "counted")
    assert client.delete(f"/rules/{rule['id']}", headers=me).status_code == 204
    assert get("/rules") == []
    # The one answered by hand keeps its answer. The other is asked again.
    assert len(get("/review")) == 2


def test_bad_pairs_are_refused(client, me, login, get, new_account, upload):
    upload(me, new_account(me), CHEQUING)
    upload(me, new_account(me, "credit_card"), CARD)
    payment, noodles = find(get, "CARD PAYMENT"), find(get, "NOODLE HOUSE")
    bad = {"outflow_id": payment["id"], "inflow_id": noodles["id"]}
    assert client.post("/transfers/confirm", json=bad, headers=me).status_code == 422

    stranger = login("alex@example.com")
    pair = {"outflow_id": payment["id"], "inflow_id": payment["pair_id"]}
    assert client.post("/transfers/undo", json=pair, headers=stranger).status_code == 404
    url = f"/transactions/{payment['id']}"
    body = {"treat_as": "moved"}
    assert client.put(f"{url}/answer", json=body, headers=stranger).status_code == 404
    body = {"category": "fun"}
    assert client.patch(f"{url}/category", json=body, headers=stranger).status_code == 404


def test_category_change_can_apply_to_past_and_future(client, me, get, new_account, upload):
    account = new_account(me)
    upload(me, account, HEADER + "2026-12-01,ZED #1,-5.00\n2026-12-02,ZED #2,-5.00\n")
    url = f"/transactions/{find(get, 'ZED #1')['id']}/category"
    client.patch(url, json={"category": "fun", "apply_to_similar": True}, headers=me)
    upload(me, account, HEADER + "2026-12-03,ZED #3,-5.00\n")
    assert {t["category"] for t in get("/transactions")["items"]} == {"fun"}
    reply = client.patch(url, json={"category": "nonsense"}, headers=me)
    assert reply.status_code == 422


def test_undoing_an_upload_and_deleting_an_account(client, me, get, new_account, upload):
    chequing, card = new_account(me), new_account(me, "credit_card")
    upload(me, chequing, CHEQUING)
    wrong = upload(me, card, CARD).json()["import_id"]
    client.delete(f"/imports/{wrong}", headers=me)
    assert money(get("/summary"))["waiting"] == 500
    client.delete(f"/accounts/{chequing}", headers=me)
    assert get("/transactions")["total"] == 0
    assert [a["id"] for a in get("/accounts")] == [card]


def test_currencies_are_never_added_together(client, me, get, new_account, upload):
    upload(me, new_account(me), HEADER + "2026-12-01,FOOD,-10.00\n")
    body = {"name": "US", "kind": "chequing", "currency": "USD"}
    us = client.post("/accounts", json=body, headers=me).json()["id"]
    upload(me, us, HEADER + "2026-12-01,FOOD,-7.00\n")
    assert money(get("/summary?currency=CAD"))["spent"] == 10
    assert money(get("/summary?currency=USD"))["spent"] == 7


def test_accounts_remember_their_bank(client, me, get):
    body = {"name": "TD chequing", "kind": "chequing", "bank": "td"}
    client.post("/accounts", json=body, headers=me)
    assert get("/accounts")[0]["bank"] == "td"
    assert client.post("/accounts", json=body | {"bank": "x"}, headers=me).status_code == 422


def test_search_treats_symbols_as_text(me, get, new_account, upload):
    upload(me, new_account(me), HEADER + "2026-12-01,50% OFF,-1.00\n2026-12-01,FOOD,-1.00\n")
    assert get("/transactions?search=%25")["total"] == 1


def test_empty_summary(get):
    summary = get("/summary")
    assert summary["month"] is None
    assert summary["months"] == []


def test_demo_shows_every_feature(client):
    token = client.post("/auth/demo").json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    months = client.get("/summary", headers=headers).json()["months"]

    # The feature people should remember has to be there: a card payment matched
    # to the card it paid off, and left out of spending.
    moved = client.get("/transactions?flow=moved&limit=200", headers=headers).json()["items"]
    by_id = {t["id"]: t for t in moved}
    payments = [t for t in moved if t["name"] == "CIBC CARD BILL PAYMENT"]
    assert payments
    for payment in payments:
        other = by_id[payment["pair_id"]]
        assert other["account_kind"] == "credit_card"
        assert Decimal(other["amount"]) == -Decimal(payment["amount"])

    assert len(months) == 4
    for month in months:
        money(client.get(f"/summary?month={month}", headers=headers).json())
    review = client.get("/review", headers=headers).json()
    assert any(len(q["candidates"]) == 2 for q in review)
    names = {r["merchant"] for r in client.get("/recurring", headers=headers).json()}
    assert "RIVER VALLEY GYM" in names
    assert "SUPERSTORE" not in names  # regular shopping isn't a subscription


@pytest.mark.parametrize("today", [date(2026, 1, 1), date(2024, 2, 29), date(2026, 3, 31)])
def test_demo_statements_work_on_any_day(today):
    from app.services.csv_formats import FORMATS, parse_csv
    from app.services.demo import demo_statements

    files = demo_statements(today)
    for key, name in (("bmo", "bmo_bank_account"), ("card", "cibc"), ("savings", "cibc")):
        assert all(row.posted_on <= today for row in parse_csv(files[key].encode(), FORMATS[name]))


def test_login_attempts_are_limited(client):
    form = {"username": "a@example.com", "password": "wrong"}
    codes = [client.post("/auth/login", data=form).status_code for _ in range(21)]
    assert codes[-1] == 429
    assert set(codes[:-1]) == {401}


def test_merchant_names_and_categories():
    assert merchant_key("[PR]TIM HORTONS #284") == merchant_key("TIM HORTONS #91") == "TIM HORTONS"
    assert guess_category("TIM HORTONS") == "eating_out"
    assert merchant_key("SEND E-TFR ***k7W") == merchant_key("SEND E-TFR ***Pq2")
    assert merchant_key("withdrawal Rent Co Ltd") == "RENT CO LTD"
    assert merchant_key("withdrawal") == "WITHDRAWAL"
    assert guess_category("BARBER") == "other"  # whole words only, so not "BAR"


def test_recurring():
    def charges(days, amounts):
        return [
            Charge("GYM", "CAD", day, Decimal(amount))
            for day, amount in zip(days, amounts, strict=True)
        ]

    monthly = [date(2026, 9, 5), date(2026, 10, 5), date(2026, 11, 5)]
    (gym,) = find_recurring(charges(monthly, ["30", "30", "33"]), date(2026, 11, 20))
    assert (gym.rhythm, gym.amount, gym.previous_amount) == ("monthly", Decimal(33), Decimal(30))
    assert gym.next_expected == date(2026, 12, 5)
    assert find_recurring(charges(monthly, ["30", "30", "90"]), date(2026, 11, 20)) == []
    assert find_recurring(charges(monthly, ["30", "30", "30"]), date(2027, 3, 1)) == []
