"""Decides what every transaction means for the totals.

This is where the matcher meets the database. It runs after every change, so
uploading a second account can settle questions about the first.
"""

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Account, MerchantRule, Transaction, TransferMatch, User
from app.services.categories import guess_category, is_named_bill, is_shop, merchant_key
from app.services.matcher import Status, Txn, looks_like_transfer, match_transfers, route


def lock_user(db: Session, user_id: int) -> None:
    """One change at a time per user, so two requests can't undo each other."""
    if db.scalar(select(User.id).where(User.id == user_id).with_for_update()) is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please log in again")


def _flow(row: Transaction, txn: Txn, in_match: bool, waiting: bool, answer: str | None) -> str:
    if in_match:
        return "moved"
    if answer == "moved":
        return "moved"
    if answer is None:
        if txn.amount > 0 and txn.account_kind == "credit_card" and looks_like_transfer(txn):
            return "moved"  # paying off a card is never income
        if waiting or (txn.amount > 0 and looks_like_transfer(txn)):
            return "pending"
    if txn.amount < 0:
        return "spending"
    # Money back on a card is a refund, not a paycheque.
    return "refund" if txn.account_kind == "credit_card" else "income"


def refresh(db: Session, user_id: int) -> None:
    """Rerun matching and update every transaction. Call lock_user() first."""
    db.flush()
    rows = db.execute(
        select(Transaction, Account.kind, Account.currency)
        .join(Account, Account.id == Transaction.account_id)
        .where(Account.user_id == user_id)
    ).all()
    rules = {
        rule.merchant: rule
        for rule in db.scalars(select(MerchantRule).where(MerchantRule.user_id == user_id))
    }
    own_ids = (
        select(Transaction.id)
        .join(Account, Account.id == Transaction.account_id)
        .where(Account.user_id == user_id)
    )
    db.execute(
        delete(TransferMatch).where(
            TransferMatch.outflow_id.in_(own_ids), TransferMatch.status.in_(["auto", "review"])
        )
    )
    kept = db.execute(
        select(TransferMatch.outflow_id, TransferMatch.inflow_id, TransferMatch.status).where(
            TransferMatch.outflow_id.in_(own_ids)
        )
    ).all()
    confirmed = [(m.outflow_id, m.inflow_id) for m in kept if m.status == "confirmed"]
    rejected = [(m.outflow_id, m.inflow_id) for m in kept if m.status == "rejected"]

    txns: dict[int, Txn] = {}
    for row, kind, currency in rows:
        if not row.merchant:
            row.merchant = merchant_key(row.description)
        if not row.category_by_user:
            rule = rules.get(row.merchant)
            row.category = (rule and rule.category) or guess_category(row.merchant)
        txns[row.id] = Txn(
            row.id,
            row.account_id,
            kind,
            row.posted_on,
            row.amount,
            currency,
            row.description,
            row.merchant,
        )

    def clearly_spending(row: Transaction) -> bool:
        """Rent, phone bills and shops are never half of a transfer."""
        if row.amount > 0:
            return False
        return is_named_bill(row.merchant) or (
            not looks_like_transfer(txns[row.id]) and is_shop(row.merchant, row.category)
        )

    counted = {row.id for row, _, _ in rows if row.treat_as == "counted" or clearly_spending(row)}
    # Once the user confirms a route, the same transfer next month just works.
    trusted = {
        route(txns[out_id], txns[in_id])
        for out_id, in_id in confirmed
        if out_id in txns and in_id in txns
    }
    decisions = match_transfers(
        [txn for txn in txns.values() if txn.id not in counted], confirmed, rejected, trusted
    )

    in_match = {txn_id for pair in confirmed for txn_id in pair}
    waiting: set[int] = set()
    for decision in decisions:
        if decision.status is Status.MATCHED:
            in_match |= {decision.outflow_id, decision.inflow_id}
            options, label = [decision.inflow_id], "auto"
        else:
            waiting.add(decision.outflow_id)
            options, label = decision.candidate_ids, "review"
        for inflow_id in options:
            db.add(
                TransferMatch(
                    outflow_id=decision.outflow_id,
                    inflow_id=inflow_id,
                    score=decision.score,
                    status=label,
                )
            )

    for row, _, _ in rows:
        rule = rules.get(row.merchant)
        answer = row.treat_as or (rule.treat_as if rule else None)
        row.flow = _flow(row, txns[row.id], row.id in in_match, row.id in waiting, answer)
    db.flush()
