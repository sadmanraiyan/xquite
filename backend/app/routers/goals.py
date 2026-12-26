from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.models import Account, Goal, User
from app.routers.accounts import owned_account
from app.schemas import AddMoneyIn, GoalIn, GoalOut
from app.security import DB, CurrentUser
from app.services.goals import SAVED_NOW, saved_now
from app.services.ledger import lock_user

router = APIRouter(prefix="/goals", tags=["goals"])


def owned_goal(goal_id: int, user: User, db: DB) -> Goal:
    goal = db.scalar(select(Goal).where(Goal.id == goal_id, Goal.user_id == user.id))
    if goal is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Goal not found")
    return goal


def goal_account(body: GoalIn, user: User, db: DB, goal_id: int | None = None) -> Account | None:
    """The account this goal follows, after checking that it can."""
    if body.account_id is None:
        return None
    account = owned_account(body.account_id, user, db)
    if account.kind == "credit_card":
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "A credit card can't hold savings"
        )
    other = db.scalar(select(Goal).where(Goal.account_id == account.id, Goal.id != (goal_id or 0)))
    if other:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"{account.name} is already used for {other.name}"
        )
    return account


@router.get("", response_model=list[GoalOut])
def list_goals(user: CurrentUser, db: DB):
    rows = db.execute(
        select(Goal, Account.name, SAVED_NOW)
        .outerjoin(Account, Account.id == Goal.account_id)
        .where(Goal.user_id == user.id)
        .order_by(Goal.id)
    )
    return [
        GoalOut(
            id=goal.id,
            name=goal.name,
            target=goal.target,
            target_date=goal.target_date,
            account_id=goal.account_id,
            account_name=account_name,
            currency=goal.currency,
            saved=saved,
        )
        for goal, account_name, saved in rows
    ]


@router.post("", status_code=201)
def create_goal(body: GoalIn, user: CurrentUser, db: DB) -> dict[str, int]:
    lock_user(db, user.id)
    account = goal_account(body, user, db)
    goal = Goal(
        user_id=user.id,
        saved_on=body.today,
        **body.model_dump(exclude={"today", "currency"}),
        currency=account.currency if account else body.currency,
    )
    db.add(goal)
    db.commit()
    return {"id": goal.id}


@router.put("/{goal_id}", status_code=204)
def edit_goal(goal_id: int, body: GoalIn, user: CurrentUser, db: DB) -> None:
    lock_user(db, user.id)
    goal = owned_goal(goal_id, user, db)
    account = goal_account(body, user, db, goal_id)
    # Only start counting again from today if the money itself was changed.
    # Otherwise renaming a goal would skip statements not uploaded yet.
    if body.account_id != goal.account_id or body.saved != saved_now(db, goal):
        goal.saved, goal.saved_on = body.saved, body.today
    goal.name, goal.target, goal.target_date = body.name, body.target, body.target_date
    goal.account_id = body.account_id
    if account:
        goal.currency = account.currency
    db.commit()


@router.post("/{goal_id}/money", status_code=204)
def add_money(goal_id: int, body: AddMoneyIn, user: CurrentUser, db: DB) -> None:
    lock_user(db, user.id)
    goal = owned_goal(goal_id, user, db)
    if goal.account_id is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This goal follows an account, so upload a statement instead"
        )
    if goal.saved + body.amount < 0:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "That's more than you have saved"
        )
    goal.saved += body.amount
    db.commit()


@router.delete("/{goal_id}", status_code=204)
def delete_goal(goal_id: int, user: CurrentUser, db: DB) -> None:
    db.delete(owned_goal(goal_id, user, db))
    db.commit()
