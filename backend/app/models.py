"""Database tables.

Sign rule used everywhere: money out is negative, money in is positive.
Money is NUMERIC in the database and Decimal in Python, never float.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    # Demo users come from the "Try the demo" button and are deleted after a day.
    is_demo: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


BANKS = ("bmo", "cibc", "td", "rbc", "scotiabank", "amex", "other")


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint("kind in ('chequing', 'savings', 'credit_card')", name="ck_account_kind"),
        CheckConstraint(f"bank in {BANKS}", name="ck_account_bank"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(20))
    currency: Mapped[str] = mapped_column(String(3), default="CAD")
    bank: Mapped[str | None] = mapped_column(String(20))


class Goal(Base):
    """Something the user is saving for.

    `saved` is what they had at the end of `saved_on`. If the goal follows an
    account, everything after that day comes from the account's statements.
    """

    __tablename__ = "goals"
    __table_args__ = (
        # Two goals can't both claim the money in one account.
        UniqueConstraint("account_id", name="uq_goal_account"),
        CheckConstraint("target > 0", name="ck_goal_target"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(100))
    currency: Mapped[str] = mapped_column(String(3))
    target: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    target_date: Mapped[date | None]
    saved: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    saved_on: Mapped[date]


class Import(Base):
    """One uploaded file. Lets us trace any transaction back to its source."""

    __tablename__ = "imports"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), index=True
    )
    filename: Mapped[str] = mapped_column(String(255))
    file_sha256: Mapped[str] = mapped_column(String(64))
    csv_format: Mapped[str] = mapped_column(String(50))
    rows_in_file: Mapped[int]
    rows_added: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        # Two identical coffees are occurrence 1 and 2. The database itself
        # refuses a second "occurrence 1", so duplicates can't sneak in.
        UniqueConstraint("account_id", "fingerprint", "occurrence", name="uq_txn_occurrence"),
        Index("ix_txn_account_date", "account_id", "posted_on"),
        CheckConstraint(
            "flow in ('spending', 'refund', 'income', 'moved', 'pending')", name="ck_txn_flow"
        ),
        CheckConstraint("treat_as in ('counted', 'moved')", name="ck_txn_treat_as"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"))
    import_id: Mapped[int] = mapped_column(ForeignKey("imports.id", ondelete="CASCADE"), index=True)
    posted_on: Mapped[date]
    description: Mapped[str] = mapped_column(String(500))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    fingerprint: Mapped[str] = mapped_column(String(64))
    occurrence: Mapped[int]
    raw_row: Mapped[list] = mapped_column(JSON)

    # Description without codes and numbers, so repeat visits group together.
    merchant: Mapped[str] = mapped_column(String(500), default="", server_default="")
    category: Mapped[str] = mapped_column(String(30), default="other", server_default="other")
    category_by_user: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    # What this means for the totals. Worked out by services/ledger.py.
    flow: Mapped[str] = mapped_column(String(10), default="pending", server_default="pending")
    # The user's own answer for this one transaction, if they gave one.
    treat_as: Mapped[str | None] = mapped_column(String(10))


class MerchantRule(Base):
    """An answer the user wants applied to every transaction like it."""

    __tablename__ = "merchant_rules"
    __table_args__ = (
        UniqueConstraint("user_id", "merchant", name="uq_rule_merchant"),
        CheckConstraint("treat_as in ('counted', 'moved')", name="ck_rule_treat_as"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    merchant: Mapped[str] = mapped_column(String(500))
    category: Mapped[str | None] = mapped_column(String(30))
    treat_as: Mapped[str | None] = mapped_column(String(10))


class TransferMatch(Base):
    """A pair of transactions that are really one move between accounts."""

    __tablename__ = "transfer_matches"
    __table_args__ = (
        CheckConstraint(
            "status in ('auto', 'review', 'confirmed', 'rejected')", name="ck_match_status"
        ),
        CheckConstraint("outflow_id <> inflow_id", name="ck_match_two_sides"),
        # One to one only: a transaction can sit in at most one active match.
        Index(
            "uq_active_outflow",
            "outflow_id",
            unique=True,
            postgresql_where=text("status in ('auto', 'confirmed')"),
        ),
        Index(
            "uq_active_inflow",
            "inflow_id",
            unique=True,
            postgresql_where=text("status in ('auto', 'confirmed')"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    outflow_id: Mapped[int] = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"))
    inflow_id: Mapped[int] = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"))
    score: Mapped[int]
    status: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
