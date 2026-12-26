"""How much is saved for a goal right now."""

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Goal, Transaction

# What the user told us, plus everything their statements show after that day.
SAVED_NOW = Goal.saved + (
    select(func.coalesce(func.sum(Transaction.amount), 0))
    .where(Transaction.account_id == Goal.account_id, Transaction.posted_on > Goal.saved_on)
    .correlate(Goal)
    .scalar_subquery()
)


def saved_now(db: Session, goal: Goal) -> Decimal:
    return db.scalar(select(SAVED_NOW).where(Goal.id == goal.id))


def unlink_account(db: Session, account_id: int) -> None:
    """Keep the amount when the account behind a goal is removed."""
    goal = db.scalar(select(Goal).where(Goal.account_id == account_id))
    if goal:
        goal.saved = max(saved_now(db, goal), Decimal(0))
        goal.account_id = None
        db.flush()
