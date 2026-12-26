"""Finds money moving between your own accounts.

This file knows nothing about the database or the web. It takes a list in and
gives a list back, which makes it easy to test and easy to explain.
"""

import re
from collections import defaultdict
from collections.abc import Iterable, Set
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum


@dataclass(frozen=True)
class Txn:
    id: int
    account_id: int
    account_kind: str  # chequing, savings or credit_card
    posted_on: date
    amount: Decimal  # money out is negative
    currency: str
    description: str
    merchant: str = ""  # description without codes and numbers


class Status(StrEnum):
    MATCHED = "matched"  # confident enough to pair on our own
    REVIEW = "review"  # possible, but the user has to decide
    UNRESOLVED = "unresolved"  # looks like a transfer, other side not found


@dataclass(frozen=True)
class Decision:
    outflow_id: int
    status: Status
    inflow_id: int | None = None  # set only when MATCHED
    candidate_ids: tuple[int, ...] = ()  # the options to show when REVIEW
    score: int = 0


@dataclass(frozen=True)
class MatcherConfig:
    window_days: int = 5
    min_score: int = 60  # below this, never match automatically
    min_gap: int = 10  # best must beat second best by this much


# Whole words only, so "REPAYMENTS OFFICE" doesn't count as "PAYMENT".
PAYMENT_WORDS = re.compile(r"\b(PAYMENT|PAIEMENT|PYMT|PMT)\b", re.IGNORECASE)
# TD writes "PTS TO" and "SSV TO" for moves between your own accounts.
MOVE_WORDS = re.compile(
    r"\b(E?TRANSFER|VIREMENT|TFR|TRF|XFER|ETRF|(PTS|SSV) (TO|FR|FRM|FROM))\b", re.IGNORECASE
)
# People use e transfers to pay each other as well as themselves.
E_TRANSFER = re.compile(r"\b(E[\s-]?(TRANSFER|TFR|TRF)|INTERAC)\b", re.IGNORECASE)

# (from account, from name, to account, to name) of a transfer the user confirmed.
Route = tuple[int, str, int, str]


@dataclass(frozen=True)
class Pair:
    """An outflow and inflow that passed every hard filter."""

    outflow: Txn
    inflow: Txn
    score: int


def looks_like_transfer(txn: Txn) -> bool:
    return bool(PAYMENT_WORDS.search(txn.description) or MOVE_WORDS.search(txn.description))


def wording_fits(outflow: Txn, inflow: Txn) -> bool:
    """Is it safe to match these two without asking?

    An e transfer could be from a friend, so it never is. A "payment" should
    land on a credit card. Landing in chequing means it was probably a bill.
    """
    if not (looks_like_transfer(outflow) and looks_like_transfer(inflow)):
        return False
    if E_TRANSFER.search(outflow.description) or E_TRANSFER.search(inflow.description):
        return False
    only_a_payment = not MOVE_WORDS.search(outflow.description)
    return inflow.account_kind == "credit_card" or not only_a_payment


def route(outflow: Txn, inflow: Txn) -> Route:
    return (outflow.account_id, outflow.merchant, inflow.account_id, inflow.merchant)


def score_pair(outflow: Txn, inflow: Txn, trusted: Set[Route] = frozenset()) -> int:
    """0 to 100. The amount earns nothing, since every candidate already has it.

    Wording 60, date 25, account kinds 15. Without wording that fits, the most
    a pair can get is 55, which is under the default min_score.
    """
    days = abs((inflow.posted_on - outflow.posted_on).days)
    if route(outflow, inflow) in trusted or wording_fits(outflow, inflow):
        wording_points = 60
    elif looks_like_transfer(outflow) or looks_like_transfer(inflow):
        wording_points = 15
    else:
        wording_points = 0
    date_points = max(0, 25 - 4 * days)
    kind_points = 15 if outflow.account_kind != inflow.account_kind else 0
    return wording_points + date_points + kind_points


def find_pairs(
    txns: list[Txn],
    window_days: int,
    rejected: Set[tuple[int, int]] = frozenset(),
    trusted: Set[Route] = frozenset(),
) -> list[Pair]:
    """Apply the hard filters. Grouping by amount avoids comparing everything."""
    inflows: dict[tuple[str, Decimal], list[Txn]] = defaultdict(list)
    for txn in txns:
        if txn.amount > 0:
            inflows[txn.currency, txn.amount].append(txn)

    return [
        Pair(outflow, inflow, score_pair(outflow, inflow, trusted))
        for outflow in txns
        if outflow.amount < 0
        for inflow in inflows.get((outflow.currency, -outflow.amount), ())
        if inflow.account_id != outflow.account_id
        and abs((inflow.posted_on - outflow.posted_on).days) <= window_days
        and (outflow.id, inflow.id) not in rejected
        # Two ordinary transactions that happen to be equal aren't worth asking about.
        and (looks_like_transfer(outflow) or looks_like_transfer(inflow))
    ]


def clear_winner(pairs: list[Pair], min_gap: int) -> Pair | None:
    """The best pair, or None if second place is too close to call."""
    best, *others = sorted(pairs, key=lambda pair: pair.score, reverse=True)
    if others and best.score - others[0].score < min_gap:
        return None
    return best


def group_pairs(pairs: list[Pair]) -> tuple[dict[int, list[Pair]], dict[int, list[Pair]]]:
    by_outflow, by_inflow = defaultdict(list), defaultdict(list)
    for pair in pairs:
        by_outflow[pair.outflow.id].append(pair)
        by_inflow[pair.inflow.id].append(pair)
    return by_outflow, by_inflow


def match_transfers(
    txns: Iterable[Txn],
    confirmed: Iterable[tuple[int, int]] = (),
    rejected: Iterable[tuple[int, int]] = (),
    trusted: Set[Route] = frozenset(),
    config: MatcherConfig = MatcherConfig(),  # noqa: B008
) -> list[Decision]:
    """Return one Decision per outflow that is, or might be, a transfer.

    Ordinary purchases get no Decision at all.
    `confirmed` holds (outflow_id, inflow_id) pairs the user already approved.
    Those transactions are left out completely.
    `rejected` holds pairs the user said are not the same money.
    `trusted` holds routes the user confirmed before, so we needn't ask again.
    """
    settled = {txn_id for pair in confirmed for txn_id in pair}
    txns = sorted((t for t in txns if t.id not in settled), key=lambda t: (t.posted_on, t.id))
    rejected = set(rejected)
    # If we got one wrong before, ask instead of guessing again.
    ask_first = {outflow_id for outflow_id, _ in rejected}
    pairs = find_pairs(txns, config.window_days, rejected, trusted)
    matched: dict[int, Pair] = {}

    # A pair matches only if each side is the other's clear favourite. Removing
    # matched transactions can settle others, so repeat until nothing changes.
    while True:
        by_outflow, by_inflow = group_pairs(pairs)
        new = []
        for options in by_outflow.values():
            best = clear_winner(options, config.min_gap)
            if (
                best is not None
                and best.score >= config.min_score
                and best.outflow.id not in ask_first
                and clear_winner(by_inflow[best.inflow.id], config.min_gap) is best
            ):
                new.append(best)
        if not new:
            break
        matched.update({pair.outflow.id: pair for pair in new})
        used = {t.id for pair in new for t in (pair.outflow, pair.inflow)}
        pairs = [p for p in pairs if p.outflow.id not in used and p.inflow.id not in used]

    decisions = []
    for txn in txns:
        if pair := matched.get(txn.id):
            decisions.append(Decision(txn.id, Status.MATCHED, pair.inflow.id, score=pair.score))
        elif options := by_outflow.get(txn.id):
            options = sorted(options, key=lambda pair: pair.score, reverse=True)
            ids = tuple(pair.inflow.id for pair in options)
            decisions.append(
                Decision(txn.id, Status.REVIEW, candidate_ids=ids, score=options[0].score)
            )
        elif txn.amount < 0 and looks_like_transfer(txn):
            decisions.append(Decision(txn.id, Status.UNRESOLVED))
    return decisions
