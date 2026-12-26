"""Transfer matcher tests. Run just these with: pytest -m matcher"""

from datetime import date
from decimal import Decimal

import pytest

from app.services.matcher import Status, Txn, match_transfers

pytestmark = pytest.mark.matcher

CHEQUING, CARD, SAVINGS = (1, "chequing"), (2, "credit_card"), (3, "savings")


def txn(id, account, day, amount, description):
    account_id, kind = account
    return Txn(id, account_id, kind, date(2026, 12, day), Decimal(amount), "CAD", description)


def pay(id=1, day=10, amount="-500.00"):
    return txn(id, CHEQUING, day, amount, "ONLINE CREDIT CARD PAYMENT")


def received(id=2, day=10, amount="500.00"):
    return txn(id, CARD, day, amount, "PAYMENT RECEIVED THANK YOU")


def matched(decisions):
    return {(d.outflow_id, d.inflow_id) for d in decisions if d.status is Status.MATCHED}


def by_outflow(decisions):
    return {d.outflow_id: d for d in decisions}


def test_01_card_payment_same_day():
    assert matched(match_transfers([pay(), received()])) == {(1, 2)}


def test_02_card_payment_three_days_apart():
    assert matched(match_transfers([pay(day=10), received(day=13)])) == {(1, 2)}


def test_03_ten_days_apart_is_not_a_match():
    assert matched(match_transfers([pay(day=10), received(day=20)])) == set()


def test_04_same_account_is_not_a_match():
    reversal = txn(2, CHEQUING, 10, "500.00", "PAYMENT REVERSED")
    assert matched(match_transfers([pay(), reversal])) == set()


def test_05_one_cent_off_is_not_a_match():
    assert matched(match_transfers([pay(), received(amount="499.99")])) == set()


def test_06_two_payments_want_one_deposit():
    decisions = by_outflow(match_transfers([pay(id=1), pay(id=3), received(id=2)]))
    assert decisions[1].status is Status.REVIEW
    assert decisions[3].status is Status.REVIEW


def test_07_one_payment_has_two_deposits():
    decisions = by_outflow(match_transfers([pay(id=1), received(id=2), received(id=3)]))
    assert decisions[1].status is Status.REVIEW
    assert set(decisions[1].candidate_ids) == {2, 3}


def test_08_other_account_was_never_uploaded():
    groceries = txn(5, CHEQUING, 10, "-80.00", "GROCERY STORE")
    decisions = by_outflow(match_transfers([pay(), groceries]))
    assert decisions[1].status is Status.UNRESOLVED
    assert 5 not in decisions  # a normal purchase is not a transfer


def test_09_uploading_the_card_later_fixes_it():
    assert matched(match_transfers([pay()])) == set()
    assert matched(match_transfers([pay(), received()])) == {(1, 2)}


def test_10_refund_that_equals_a_withdrawal():
    withdrawal = txn(1, CHEQUING, 10, "-60.00", "ATM WITHDRAWAL")
    refund = txn(2, CARD, 11, "60.00", "SHOE STORE REFUND")
    assert matched(match_transfers([withdrawal, refund])) == set()


def test_bonus_confirmed_pairs_are_left_alone():
    decisions = match_transfers([pay(id=1), pay(id=3), received(id=2)], confirmed=[(1, 2)])
    assert 1 not in by_outflow(decisions)
    assert matched(decisions) == set()


# ---------- extra cases ----------


def test_refund_on_the_same_day_as_a_withdrawal():
    withdrawal = txn(1, CHEQUING, 10, "-60.00", "ATM WITHDRAWAL")
    refund = txn(2, CARD, 10, "60.00", "SHOE STORE REFUND")
    assert matched(match_transfers([withdrawal, refund])) == set()


def test_one_sided_wording_goes_to_review():
    refund = txn(2, CARD, 10, "500.00", "SHOE STORE REFUND")
    assert by_outflow(match_transfers([pay(), refund]))[1].status is Status.REVIEW


def test_window_edge():
    assert matched(match_transfers([pay(day=10), received(day=15)])) == {(1, 2)}
    assert matched(match_transfers([pay(day=10), received(day=16)])) == set()


def test_different_currency_is_not_a_match():
    dollars = Txn(2, 2, "credit_card", date(2026, 12, 10), Decimal("500"), "USD", "PAYMENT")
    assert matched(match_transfers([pay(), dollars])) == set()


def test_deposit_can_post_before_the_withdrawal():
    assert matched(match_transfers([pay(day=12), received(day=10)])) == {(1, 2)}


def test_clear_winner_takes_the_deposit_and_the_loser_is_unresolved():
    decisions = by_outflow(match_transfers([pay(id=1, day=10), pay(id=3, day=14), received(id=2)]))
    assert decisions[1].inflow_id == 2
    assert decisions[3].status is Status.UNRESOLVED


def test_settling_one_match_can_settle_another():
    # Payment 1 can't choose between deposits 2 and 4 until payment 3 claims 4.
    # Payment 3 can't take 2, since both are in savings.
    first = txn(1, CHEQUING, 10, "-500.00", "TRANSFER OUT")
    into_savings = txn(2, SAVINGS, 13, "500.00", "TRANSFER IN")
    from_savings = txn(3, SAVINGS, 14, "-500.00", "TRANSFER OUT")
    into_card = received(id=4, day=14)
    alone = by_outflow(match_transfers([first, into_savings, into_card]))
    assert alone[1].status is Status.REVIEW
    together = match_transfers([first, into_savings, from_savings, into_card])
    assert matched(together) == {(1, 2), (3, 4)}


def test_order_of_rows_does_not_matter():
    txns = [pay(1, 1), received(2, 2), pay(3, 9), received(4, 10), pay(5, 20)]
    assert match_transfers(txns) == match_transfers(reversed(txns))


def test_a_friend_paying_you_back_is_never_matched_automatically():
    bill = txn(1, CHEQUING, 10, "-80.00", "UTILITY BILL PAYMENT")
    friend = txn(2, SAVINGS, 10, "80.00", "E TRANSFER FROM ROOMMATE")
    assert by_outflow(match_transfers([bill, friend]))[1].status is Status.REVIEW
    sent = txn(3, CHEQUING, 10, "-80.00", "INTERAC E-TRANSFER SENT")
    assert by_outflow(match_transfers([sent, friend]))[3].status is Status.REVIEW


def test_a_payment_landing_in_savings_is_not_automatic():
    deposit = txn(2, SAVINGS, 10, "500.00", "TRANSFER IN")
    assert by_outflow(match_transfers([pay(), deposit]))[1].status is Status.REVIEW


def test_a_route_you_confirmed_before_is_automatic():
    def move(id, account, amount, name):
        return Txn(id, *account, date(2026, 12, 10), Decimal(amount), "CAD", name, name)

    out, into = move(1, CHEQUING, "-80", "E TRANSFER ME"), move(2, SAVINGS, "80", "E TRANSFER IN")
    assert matched(match_transfers([out, into])) == set()
    trusted = {(1, "E TRANSFER ME", 3, "E TRANSFER IN")}
    assert matched(match_transfers([out, into], trusted=trusted)) == {(1, 2)}


@pytest.mark.parametrize(
    ("out", "into"),
    [
        ("AMEX BILL PYMT", "PAYMENT RECEIVED - THANK YOU"),  # TD to Amex
        ("Online Banking payment - 5678 RBC VISA", "PAYMENT - THANK YOU / PAIEMENT - MERCI"),
        ("withdrawal Card Payment Visa", "payment thank you"),  # Scotiabank
        ("TFR-TO C/C", "PAYMENT - THANK YOU"),  # TD
    ],
)
def test_how_each_bank_words_a_card_payment(out, into):
    pair = [txn(1, CHEQUING, 10, "-500.00", out), txn(2, CARD, 11, "500.00", into)]
    assert matched(match_transfers(pair)) == {(1, 2)}


@pytest.mark.parametrize(
    "out", ["SEND E-TFR ***k7W", "e-Transfer sent Sam", "Free Interac E-Transfer"]
)
def test_how_each_bank_words_an_e_transfer(out):
    pair = [txn(1, CHEQUING, 10, "-80.00", out), txn(2, SAVINGS, 10, "80.00", "TRANSFER IN")]
    assert by_outflow(match_transfers(pair))[1].status is Status.REVIEW


def test_nothing_in_nothing_out():
    assert match_transfers([]) == []
