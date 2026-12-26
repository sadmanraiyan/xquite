"""Saves a CSV without double counting rows we already have.

The rule: for each identical transaction, keep the highest count seen in any
one file. Two coffees in file A and the same two in file B means two coffees.
Two in A and three in B means three.
"""

import hashlib
from collections import Counter

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Account, Import, Transaction
from app.services.categories import merchant_key
from app.services.csv_formats import FORMATS, ParsedRow, parse_csv


def fingerprint(row: ParsedRow) -> str:
    """Same date, amount and description gives the same fingerprint."""
    key = f"{row.posted_on.isoformat()}|{row.amount}|{row.description.casefold()}"
    return hashlib.sha256(key.encode()).hexdigest()


def import_csv(
    db: Session, account: Account, content: bytes, filename: str, csv_format: str
) -> Import:
    rows = parse_csv(content, FORMATS[csv_format], account.currency)

    # How many of each identical transaction this account already has.
    prints = {fingerprint(row) for row in rows}
    saved = dict(
        db.execute(
            select(Transaction.fingerprint, func.count())
            .where(Transaction.account_id == account.id, Transaction.fingerprint.in_(prints))
            .group_by(Transaction.fingerprint)
        ).all()
    )

    record = Import(
        account_id=account.id,
        filename=filename[:255],
        file_sha256=hashlib.sha256(content).hexdigest(),
        csv_format=csv_format,
        rows_in_file=len(rows),
        rows_added=0,
    )
    db.add(record)
    db.flush()

    seen: Counter[str] = Counter()
    for row in rows:
        key = fingerprint(row)
        seen[key] += 1
        if seen[key] <= saved.get(key, 0):
            continue  # an earlier file already gave us this one
        record.rows_added += 1
        db.add(
            Transaction(
                account_id=account.id,
                import_id=record.id,
                posted_on=row.posted_on,
                description=row.description,
                amount=row.amount,
                fingerprint=key,
                occurrence=seen[key],
                raw_row=row.raw,
                merchant=merchant_key(row.description),
            )
        )
    db.flush()
    return record
