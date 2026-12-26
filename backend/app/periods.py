from datetime import date
from typing import Annotated

from fastapi import Query

from app.models import Transaction

Month = Annotated[str | None, Query(pattern=r"^(19|20)\d\d-(0[1-9]|1[0-2])$")]


def in_month(month: str):
    year, number = map(int, month.split("-"))
    start = date(year, number, 1)
    end = date(year + number // 12, number % 12 + 1, 1)
    return (Transaction.posted_on >= start, Transaction.posted_on < end)
