from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import case, func, select

from app.models import Account, Transaction, TransferMatch, User
from app.periods import Month, in_month
from app.questions import needs_answer
from app.schemas import CategoryTotal, Comparison, MonthSpent, RecurringOut, Summary
from app.security import DB, CurrentUser
from app.services.categories import CATEGORIES
from app.services.recurring import Charge, find_recurring

router = APIRouter(tags=["insights"])
ZERO = Decimal("0.00")


def month_totals(
    db: DB, user: User, month: str, currency: str, through_day: int | None = None
) -> dict[str, Decimal]:
    """Money per flow, with outgoing and incoming kept apart."""
    side = case((Transaction.amount < 0, "out"), else_="in")
    query = (
        select(Transaction.flow, side, func.sum(func.abs(Transaction.amount)))
        .join(Account)
        .where(Account.user_id == user.id, Account.currency == currency, *in_month(month))
        .group_by(Transaction.flow, side)
    )
    if through_day:
        query = query.where(func.extract("day", Transaction.posted_on) <= through_day)
    totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for flow, direction, amount in db.execute(query):
        totals[f"{flow}_{direction}"] += amount
        totals[f"all_{direction}"] += amount
    return totals


def matched_out(db: DB, user: User, month: str, currency: str) -> Decimal:
    """Money out where we also found where it landed."""
    found = select(TransferMatch.outflow_id).where(TransferMatch.status.in_(["auto", "confirmed"]))
    return db.scalar(
        select(func.coalesce(func.sum(-Transaction.amount), ZERO))
        .join(Account)
        .where(
            Account.user_id == user.id,
            Account.currency == currency,
            Transaction.flow == "moved",
            Transaction.id.in_(found),
            *in_month(month),
        )
    )


def compare(db: DB, user: User, month: str, currency: str) -> Comparison | None:
    """Last month over the same days, so a half finished month isn't "cheaper"."""
    first, last = db.execute(
        select(func.min(Transaction.posted_on), func.max(Transaction.posted_on))
        .join(Account)
        .where(Account.user_id == user.id, Account.currency == currency)
    ).one()
    start = date.fromisoformat(f"{month}-01")
    before = (start - timedelta(days=1)).replace(day=1)
    if first is None or first > before + timedelta(days=6):
        return None  # we don't have enough of last month to be fair
    unfinished = f"{last:%Y-%m}" == month and last.day < monthrange(last.year, last.month)[1]
    through_day = last.day if unfinished else None
    totals = month_totals(db, user, f"{before:%Y-%m}", currency, through_day)
    return Comparison(
        month=f"{before:%Y-%m}",
        spent=totals["spending_out"] - totals["refund_in"],
        through_day=through_day,
    )


def spent_by_month(db: DB, user: User, months: list[str], currency: str) -> list[MonthSpent]:
    result = []
    for month in sorted(months)[-6:]:
        totals = month_totals(db, user, month, currency)
        result.append(MonthSpent(month=month, spent=totals["spending_out"] - totals["refund_in"]))
    return result


@router.get("/categories")
def categories() -> list[str]:
    return CATEGORIES


@router.get("/summary", response_model=Summary)
def summary(
    user: CurrentUser,
    db: DB,
    month: Month = None,
    currency: Annotated[str | None, Query(pattern=r"^[A-Z]{3}$")] = None,
):
    currencies = list(
        db.scalars(
            select(Account.currency)
            .where(Account.user_id == user.id)
            .group_by(Account.currency)
            .order_by(func.count().desc(), Account.currency)
        )
    )
    currency = currency or (currencies[0] if currencies else "CAD")
    label = func.to_char(Transaction.posted_on, "YYYY-MM")
    months = list(
        db.scalars(
            select(label)
            .join(Account)
            .where(Account.user_id == user.id, Account.currency == currency)
            .distinct()
            .order_by(label.desc())
        )
    )
    month = month or (months[0] if months else None)
    waiting_count = db.scalar(
        select(func.count())
        .select_from(Transaction)
        .join(Account)
        .where(Account.user_id == user.id, needs_answer())
    )

    totals = month_totals(db, user, month, currency) if month else defaultdict(lambda: ZERO)
    matched = matched_out(db, user, month, currency) if month else ZERO
    by_category = []
    if month:
        net = -func.sum(Transaction.amount)
        by_category = [
            CategoryTotal(category=name, amount=amount)
            for name, amount in db.execute(
                select(Transaction.category, net)
                .join(Account)
                .where(
                    Account.user_id == user.id,
                    Account.currency == currency,
                    Transaction.flow.in_(["spending", "refund"]),
                    *in_month(month),
                )
                .group_by(Transaction.category)
                .order_by(net.desc())
            )
        ]

    return Summary(
        month=month,
        months=months,
        currency=currency,
        currencies=currencies,
        all_out=totals["all_out"],
        moved=matched,
        elsewhere=totals["moved_out"] - matched,
        waiting=totals["pending_out"],
        refunds=totals["refund_in"],
        spent=totals["spending_out"] - totals["refund_in"],
        income=totals["income_in"],
        categories=by_category,
        comparison=compare(db, user, month, currency) if month else None,
        trend=spent_by_month(db, user, months, currency),
        review_count=waiting_count,
    )


@router.get("/recurring", response_model=list[RecurringOut])
def recurring(user: CurrentUser, db: DB):
    rows = db.execute(
        select(Transaction.merchant, Account.currency, Transaction.posted_on, Transaction.amount)
        .join(Account)
        .where(
            Account.user_id == user.id,
            Transaction.flow == "spending",
            Transaction.category != "cash",  # taking out cash isn't a subscription
        )
    ).all()
    if not rows:
        return []
    charges = [Charge(merchant, cur, day, -amount) for merchant, cur, day, amount in rows]
    return find_recurring(charges, as_of=max(charge.posted_on for charge in charges))
