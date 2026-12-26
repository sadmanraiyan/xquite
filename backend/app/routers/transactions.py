from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import Select, delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert

from app.models import Account, MerchantRule, Transaction, TransferMatch, User
from app.periods import Month, in_month
from app.questions import needs_answer
from app.schemas import (
    AnswerIn,
    CategoryIn,
    Flow,
    MatchOut,
    PairIn,
    ReviewItem,
    RuleOut,
    TransactionOut,
    TransactionPage,
)
from app.security import DB, CurrentUser
from app.services.categories import display_name, is_specific
from app.services.ledger import lock_user, refresh
from app.services.matcher import Txn, wording_fits

router = APIRouter(tags=["transactions"])


def with_account(user: User) -> Select:
    return (
        select(Transaction, Account.name, Account.currency, Account.kind)
        .join(Account, Account.id == Transaction.account_id)
        .where(Account.user_id == user.id)
    )


def to_out(row: Transaction, account_name: str, currency: str, kind: str) -> TransactionOut:
    return TransactionOut(
        id=row.id,
        account_id=row.account_id,
        account_name=account_name,
        account_kind=kind,
        currency=currency,
        posted_on=row.posted_on,
        name=display_name(row.description),
        merchant=row.merchant,
        amount=row.amount,
        category=row.category,
        flow=row.flow,
        treat_as=row.treat_as,
    )


def owned(txn_id: int, user: User, db: DB) -> tuple[Transaction, Account]:
    found = db.execute(
        select(Transaction, Account)
        .join(Account, Account.id == Transaction.account_id)
        .where(Transaction.id == txn_id, Account.user_id == user.id)
    ).first()
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found")
    return found


def save_rule(db: DB, user: User, merchant: str, **values: str | None) -> None:
    db.execute(
        insert(MerchantRule)
        .values(user_id=user.id, merchant=merchant, **values)
        .on_conflict_do_update(constraint="uq_rule_merchant", set_=values)
    )


def similar_to(row: Transaction, user: User):
    """Every transaction of this user with the same name."""
    mine = select(Account.id).where(Account.user_id == user.id)
    return (Transaction.account_id.in_(mine), Transaction.merchant == row.merchant)


@router.get("/transactions", response_model=TransactionPage)
def list_transactions(
    user: CurrentUser,
    db: DB,
    month: Month = None,
    account_id: int | None = None,
    flow: Flow | None = None,
    category: str | None = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    query = with_account(user)
    if month:
        query = query.where(*in_month(month))
    if account_id is not None:
        query = query.where(Transaction.account_id == account_id)
    if flow:
        query = query.where(Transaction.flow == flow)
    if category:
        # Categories only mean something for spending.
        query = query.where(
            Transaction.category == category, Transaction.flow.in_(["spending", "refund"])
        )
    if search and search.strip():
        query = query.where(Transaction.description.icontains(search.strip(), autoescape=True))

    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(
        query.order_by(Transaction.posted_on.desc(), Transaction.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    items = [to_out(*row) for row in rows]

    ids = [item.id for item in items]
    other_side: dict[int, int] = {}
    for outflow_id, inflow_id in db.execute(
        select(TransferMatch.outflow_id, TransferMatch.inflow_id).where(
            TransferMatch.status.in_(["auto", "confirmed"]),
            or_(TransferMatch.outflow_id.in_(ids), TransferMatch.inflow_id.in_(ids)),
        )
    ):
        other_side |= {outflow_id: inflow_id, inflow_id: outflow_id}
    names = dict(
        db.execute(
            select(Transaction.id, Account.name)
            .join(Account)
            .where(Transaction.id.in_(other_side.keys()))
        ).all()
    )
    for item in items:
        item.pair_id = other_side.get(item.id)
        item.pair_account = names.get(item.pair_id)
    return TransactionPage(items=items, total=total)


@router.patch("/transactions/{txn_id}/category", status_code=204)
def set_category(txn_id: int, body: CategoryIn, user: CurrentUser, db: DB) -> None:
    lock_user(db, user.id)
    row, _ = owned(txn_id, user, db)
    if body.apply_to_similar:
        save_rule(db, user, row.merchant, category=body.category)
        db.execute(
            update(Transaction)
            .where(*similar_to(row, user), Transaction.category_by_user.is_(False))
            .values(category=body.category)
            .execution_options(synchronize_session=False)
        )
    row.category, row.category_by_user = body.category, True
    db.commit()


@router.get("/transactions/{txn_id}/match", response_model=MatchOut)
def explain_match(txn_id: int, user: CurrentUser, db: DB):
    """Both halves of a transfer, and why they were put together."""
    owned(txn_id, user, db)
    match = db.scalar(
        select(TransferMatch).where(
            TransferMatch.status.in_(["auto", "confirmed"]),
            or_(TransferMatch.outflow_id == txn_id, TransferMatch.inflow_id == txn_id),
        )
    )
    if match is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This isn't part of a transfer")
    rows = {
        row[0].id: row
        for row in db.execute(
            with_account(user).where(Transaction.id.in_([match.outflow_id, match.inflow_id]))
        )
    }
    out, into = rows[match.outflow_id], rows[match.inflow_id]

    def for_matcher(row: Transaction, _name: str, currency: str, kind: str) -> Txn:
        return Txn(
            row.id, row.account_id, kind, row.posted_on, row.amount, currency, row.description
        )

    if match.status == "confirmed":
        reason = "you"
    else:
        reason = "wording" if wording_fits(for_matcher(*out), for_matcher(*into)) else "route"
    return MatchOut(
        outflow=to_out(*out),
        inflow=to_out(*into),
        days_apart=abs((into[0].posted_on - out[0].posted_on).days),
        reason=reason,
    )


# ---------- saved answers ----------


@router.get("/rules", response_model=list[RuleOut])
def list_rules(user: CurrentUser, db: DB):
    return db.scalars(
        select(MerchantRule)
        .where(
            MerchantRule.user_id == user.id,
            or_(MerchantRule.category.is_not(None), MerchantRule.treat_as.is_not(None)),
        )
        .order_by(MerchantRule.merchant)
    ).all()


@router.delete("/rules/{rule_id}", status_code=204)
def delete_rule(rule_id: int, user: CurrentUser, db: DB) -> None:
    """Stops reusing an answer. Answers given to single transactions stay."""
    lock_user(db, user.id)
    rule = db.scalar(
        select(MerchantRule).where(MerchantRule.id == rule_id, MerchantRule.user_id == user.id)
    )
    if rule is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Saved answer not found")
    db.delete(rule)
    refresh(db, user.id)
    db.commit()


# ---------- the review screen ----------


@router.get("/review", response_model=list[ReviewItem])
def review_list(user: CurrentUser, db: DB):
    """Everything we couldn't settle on our own, oldest question last."""
    waiting = [
        to_out(*row)
        for row in db.execute(
            with_account(user)
            .where(needs_answer())
            .order_by(Transaction.posted_on.desc(), Transaction.id.desc())
        )
    ]
    ids = [item.id for item in waiting]
    options: dict[int, list[int]] = {}
    for outflow_id, inflow_id in db.execute(
        select(TransferMatch.outflow_id, TransferMatch.inflow_id)
        .where(TransferMatch.outflow_id.in_(ids), TransferMatch.status.in_(["review", "rejected"]))
        .order_by(TransferMatch.score.desc(), TransferMatch.id)
    ):
        options.setdefault(outflow_id, []).append(inflow_id)

    taken = select(TransferMatch.inflow_id).where(TransferMatch.status.in_(["auto", "confirmed"]))
    wanted = {inflow_id for group in options.values() for inflow_id in group}
    details = {
        row[0].id: to_out(*row)
        for row in db.execute(
            with_account(user).where(Transaction.id.in_(wanted), Transaction.id.not_in(taken))
        )
    }
    names = [item.merchant for item in waiting]
    return [
        ReviewItem(
            transaction=item,
            candidates=[details[i] for i in options.get(item.id, []) if i in details],
            similar=names.count(item.merchant) - 1,
            remember=is_specific(item.merchant),
        )
        for item in waiting
    ]


@router.put("/transactions/{txn_id}/answer", status_code=204)
def answer(txn_id: int, body: AnswerIn, user: CurrentUser, db: DB) -> None:
    """counted: real spending or income. moved: it stayed with the user."""
    lock_user(db, user.id)
    row, _ = owned(txn_id, user, db)
    paired = db.scalar(
        select(TransferMatch.id).where(
            TransferMatch.status == "confirmed",
            or_(TransferMatch.outflow_id == row.id, TransferMatch.inflow_id == row.id),
        )
    )
    if paired:
        raise HTTPException(status.HTTP_409_CONFLICT, "Undo the transfer first")
    row.treat_as = body.treat_as
    if body.treat_as is None:
        # Undo has to clear the saved rule as well, or it would answer again.
        db.execute(
            update(MerchantRule)
            .where(MerchantRule.user_id == user.id, MerchantRule.merchant == row.merchant)
            .values(treat_as=None)
        )
    elif body.apply_to_similar:
        save_rule(db, user, row.merchant, treat_as=body.treat_as)
    refresh(db, user.id)
    db.commit()


def checked_pair(body: PairIn, user: User, db: DB) -> None:
    out, out_account = owned(body.outflow_id, user, db)
    into, in_account = owned(body.inflow_id, user, db)
    if not (
        out.amount < 0
        and into.amount == -out.amount
        and out_account.id != in_account.id
        and out_account.currency == in_account.currency
    ):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Those two can't be the same transfer"
        )


def set_pair(body: PairIn, new_status: str, db: DB) -> None:
    this_pair = (
        TransferMatch.outflow_id == body.outflow_id,
        TransferMatch.inflow_id == body.inflow_id,
    )
    score = db.scalar(select(TransferMatch.score).where(*this_pair)) or 0
    db.execute(delete(TransferMatch).where(*this_pair))
    db.add(
        TransferMatch(
            outflow_id=body.outflow_id, inflow_id=body.inflow_id, score=score, status=new_status
        )
    )


@router.post("/transfers/confirm", status_code=204)
def confirm_transfer(body: PairIn, user: CurrentUser, db: DB) -> None:
    lock_user(db, user.id)
    checked_pair(body, user, db)
    both = [body.outflow_id, body.inflow_id]
    touching = or_(TransferMatch.outflow_id.in_(both), TransferMatch.inflow_id.in_(both))
    clash = db.scalar(
        select(TransferMatch.id).where(
            touching,
            TransferMatch.status == "confirmed",
            ~(
                (TransferMatch.outflow_id == body.outflow_id)
                & (TransferMatch.inflow_id == body.inflow_id)
            ),
        )
    )
    if clash:
        raise HTTPException(status.HTTP_409_CONFLICT, "One of those is already in a transfer")
    # The user's word beats our guess.
    db.execute(delete(TransferMatch).where(touching, TransferMatch.status == "auto"))
    db.execute(update(Transaction).where(Transaction.id.in_(both)).values(treat_as=None))
    set_pair(body, "confirmed", db)
    refresh(db, user.id)
    db.commit()


@router.post("/transfers/undo", status_code=204)
def undo_transfer(body: PairIn, user: CurrentUser, db: DB) -> None:
    lock_user(db, user.id)
    checked_pair(body, user, db)
    set_pair(body, "rejected", db)
    refresh(db, user.id)
    db.commit()
