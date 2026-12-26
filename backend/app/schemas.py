from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.services.categories import CATEGORIES

Flow = Literal["spending", "refund", "income", "moved", "pending"]


class FromRow(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class SignUp(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)


class UserOut(FromRow):
    id: int
    email: str
    is_demo: bool


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AccountIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)
    kind: Literal["chequing", "savings", "credit_card"]
    currency: str = Field(default="CAD", pattern=r"^[A-Z]{3}$")
    bank: Literal["bmo", "cibc", "td", "rbc", "scotiabank", "amex", "other"] | None = None


class AccountOut(FromRow, AccountIn):
    id: int
    transaction_count: int = 0
    latest: date | None = None


Money = Annotated[Decimal, Field(max_digits=13, decimal_places=2)]


class GoalIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)
    target: Money = Field(gt=0)
    target_date: date | None = None
    account_id: int | None = None  # None means it's kept somewhere else
    currency: str = Field(default="CAD", pattern=r"^[A-Z]{3}$")
    saved: Money = Field(ge=0)
    today: date  # the user's own date, which can differ from the server's


class GoalOut(BaseModel):
    id: int
    name: str
    target: Decimal
    target_date: date | None
    account_id: int | None
    account_name: str | None
    currency: str
    saved: Decimal  # right now, statements included


class AddMoneyIn(BaseModel):
    amount: Money  # negative takes money out


class ImportOut(BaseModel):
    import_id: int
    rows_in_file: int
    rows_added: int
    duplicates_skipped: int
    needs_review: int
    # Transfers this file completed, and what they would have added to spending.
    matched: int
    matched_amount: Decimal


class ImportHistory(FromRow):
    id: int
    account_id: int
    filename: str
    rows_in_file: int
    rows_added: int
    created_at: datetime


class TransactionOut(BaseModel):
    id: int
    account_id: int
    account_name: str
    account_kind: Literal["chequing", "savings", "credit_card"]
    currency: str
    posted_on: date
    name: str
    merchant: str
    amount: Decimal
    category: str
    flow: Flow
    treat_as: str | None
    # The other half, when this is a matched transfer.
    pair_id: int | None = None
    pair_account: str | None = None


class TransactionPage(BaseModel):
    items: list[TransactionOut]
    total: int


class ReviewItem(BaseModel):
    transaction: TransactionOut
    candidates: list[TransactionOut]
    similar: int  # how many other waiting transactions have the same name
    remember: bool  # is the name clear enough to reuse the answer by default


class MatchOut(BaseModel):
    """Why two transactions were treated as one transfer."""

    outflow: TransactionOut
    inflow: TransactionOut
    days_apart: int
    # you: confirmed by hand. wording: both sides read like a transfer.
    # route: same as one the user confirmed before.
    reason: Literal["you", "wording", "route"]


class RuleOut(FromRow):
    """An answer that is reused for every transaction with this exact name."""

    id: int
    merchant: str
    category: str | None
    treat_as: Literal["counted", "moved"] | None


class CategoryIn(BaseModel):
    category: str
    apply_to_similar: bool = False

    @field_validator("category")
    @classmethod
    def known(cls, value: str) -> str:
        if value not in CATEGORIES:
            raise ValueError("Unknown category")
        return value


class AnswerIn(BaseModel):
    # None clears the answer and asks again.
    treat_as: Literal["counted", "moved"] | None
    apply_to_similar: bool = False


class PairIn(BaseModel):
    outflow_id: int
    inflow_id: int


class CategoryTotal(BaseModel):
    category: str
    amount: Decimal


class Comparison(BaseModel):
    month: str
    spent: Decimal
    # Set when the month isn't over: both months are counted up to this day.
    through_day: int | None


class MonthSpent(BaseModel):
    month: str
    spent: Decimal


class Summary(BaseModel):
    month: str | None
    months: list[str]
    currency: str
    currencies: list[str]
    # all_out - moved - elsewhere - waiting - refunds = spent, always.
    all_out: Decimal
    moved: Decimal  # both sides found
    elsewhere: Decimal  # the user said it went to an account that isn't here
    waiting: Decimal
    refunds: Decimal
    spent: Decimal
    income: Decimal
    categories: list[CategoryTotal]
    comparison: Comparison | None
    trend: list[MonthSpent]  # oldest first, up to six months
    review_count: int


class RecurringOut(FromRow):
    merchant: str
    currency: str
    rhythm: str
    amount: Decimal
    previous_amount: Decimal | None
    last_charged: date
    next_expected: date
