from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from sqlalchemy import func, or_, select

from app.config import settings
from app.models import Account, Import, Transaction, TransferMatch, User
from app.questions import needs_answer
from app.schemas import AccountIn, AccountOut, ImportHistory, ImportOut
from app.security import DB, CurrentUser
from app.services.csv_formats import FORMATS, CsvError
from app.services.goals import unlink_account
from app.services.importer import import_csv
from app.services.ledger import lock_user, refresh

router = APIRouter(tags=["accounts"])


def owned_account(account_id: int, user: User, db: DB) -> Account:
    account = db.scalar(select(Account).where(Account.id == account_id, Account.user_id == user.id))
    if account is None:
        # Same answer for "doesn't exist" and "belongs to someone else".
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Account not found")
    return account


@router.post("/accounts", response_model=AccountOut, status_code=201)
def create_account(body: AccountIn, user: CurrentUser, db: DB):
    account = Account(user_id=user.id, **body.model_dump())
    db.add(account)
    db.commit()
    return account


@router.get("/accounts", response_model=list[AccountOut])
def list_accounts(user: CurrentUser, db: DB):
    rows = db.execute(
        select(Account, func.count(Transaction.id), func.max(Transaction.posted_on))
        .outerjoin(Transaction, Transaction.account_id == Account.id)
        .where(Account.user_id == user.id)
        .group_by(Account.id)
        .order_by(Account.id)
    )
    return [
        AccountOut(
            id=account.id,
            name=account.name,
            kind=account.kind,
            currency=account.currency,
            bank=account.bank,
            transaction_count=count,
            latest=latest,
        )
        for account, count, latest in rows
    ]


@router.delete("/accounts/{account_id}", status_code=204)
def delete_account(account_id: int, user: CurrentUser, db: DB) -> None:
    lock_user(db, user.id)
    account = owned_account(account_id, user, db)
    unlink_account(db, account.id)
    db.delete(account)
    refresh(db, user.id)
    db.commit()


@router.post("/accounts/{account_id}/imports", response_model=ImportOut, status_code=201)
def upload_csv(
    account_id: int,
    user: CurrentUser,
    db: DB,
    file: Annotated[UploadFile, File()],
    csv_format: Annotated[str, Form()],
):
    if csv_format not in FORMATS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Unknown CSV format")
    content = file.file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "That file is over 2 MB")

    lock_user(db, user.id)
    account = owned_account(account_id, user, db)
    try:
        record = import_csv(db, account, content, file.filename or "upload.csv", csv_format)
    except CsvError as error:
        db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, error.problems) from None
    refresh(db, user.id)
    waiting = db.scalar(
        select(func.count())
        .select_from(Transaction)
        .join(Account)
        .where(Account.user_id == user.id, needs_answer())
    )
    new_rows = select(Transaction.id).where(Transaction.import_id == record.id)
    matched, matched_amount = db.execute(
        select(func.count(), func.coalesce(func.sum(-Transaction.amount), 0))
        .select_from(TransferMatch)
        .join(Transaction, Transaction.id == TransferMatch.outflow_id)
        .where(
            TransferMatch.status.in_(["auto", "confirmed"]),
            or_(TransferMatch.outflow_id.in_(new_rows), TransferMatch.inflow_id.in_(new_rows)),
        )
    ).one()
    db.commit()
    return ImportOut(
        import_id=record.id,
        rows_in_file=record.rows_in_file,
        rows_added=record.rows_added,
        duplicates_skipped=record.rows_in_file - record.rows_added,
        needs_review=waiting,
        matched=matched,
        matched_amount=matched_amount,
    )


@router.get("/imports", response_model=list[ImportHistory])
def list_imports(user: CurrentUser, db: DB):
    return db.scalars(
        select(Import)
        .join(Account)
        .where(Account.user_id == user.id)
        .order_by(Import.id.desc())
        .limit(100)
    ).all()


@router.delete("/imports/{import_id}", status_code=204)
def undo_import(import_id: int, user: CurrentUser, db: DB) -> None:
    """Removes the rows this upload added. For when it was the wrong file."""
    lock_user(db, user.id)
    record = db.scalar(
        select(Import).join(Account).where(Import.id == import_id, Account.user_id == user.id)
    )
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Upload not found")
    db.delete(record)
    refresh(db, user.id)
    db.commit()
