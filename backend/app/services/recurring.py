"""Finds subscriptions: the same shop, a similar amount, a steady rhythm."""

from calendar import monthrange
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from itertools import pairwise
from statistics import median

# name: (shortest gap, longest gap, charges needed, months between)
RHYTHMS = {"monthly": (26, 35, 3, 1), "yearly": (350, 380, 2, 12)}


def months_later(day: date, months: int) -> date:
    """The 31st moves to the 30th, or the 28th, in shorter months."""
    years, month = divmod(day.month - 1 + months, 12)
    year, month = day.year + years, month + 1
    return date(year, month, min(day.day, monthrange(year, month)[1]))


@dataclass(frozen=True)
class Charge:
    merchant: str
    currency: str
    posted_on: date
    amount: Decimal  # positive


@dataclass(frozen=True)
class Recurring:
    merchant: str
    currency: str
    rhythm: str
    amount: Decimal  # the latest charge
    previous_amount: Decimal | None  # set only if the price changed
    last_charged: date
    next_expected: date


def find_recurring(charges: Iterable[Charge], as_of: date) -> list[Recurring]:
    groups: dict[tuple[str, str], list[Charge]] = defaultdict(list)
    for charge in charges:
        groups[charge.merchant, charge.currency].append(charge)

    found = []
    for (merchant, currency), group in groups.items():
        group.sort(key=lambda charge: charge.posted_on)
        gaps = [(b.posted_on - a.posted_on).days for a, b in pairwise(group)]
        middle = median(charge.amount for charge in group)
        # One price change is normal. More than that is just shopping.
        price_changes = sum(a.amount != b.amount for a, b in pairwise(group))
        steady = price_changes <= 1 and all(
            abs(charge.amount - middle) <= middle * Decimal("0.2") for charge in group
        )
        if not gaps or not steady:
            continue
        for rhythm, (low, high, needed, months) in RHYTHMS.items():
            last = group[-1]
            stopped = (as_of - last.posted_on).days > high + 10
            if len(group) >= needed and all(low <= gap <= high for gap in gaps) and not stopped:
                before = group[-2].amount
                found.append(
                    Recurring(
                        merchant,
                        currency,
                        rhythm,
                        last.amount,
                        before if before != last.amount else None,
                        last.posted_on,
                        months_later(last.posted_on, months),
                    )
                )
    return sorted(found, key=lambda item: item.amount, reverse=True)
