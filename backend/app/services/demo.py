"""Made up statements for the demo, in the real BMO and CIBC layouts.

They go through the normal importer, so the demo shows the real app working.
"""

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models import Account, Goal, User
from app.services.importer import import_csv

CARD = "0000********0000"


def _months(today: date, count: int) -> list[date]:
    first = today.replace(day=1)
    months = [first]
    while len(months) < count:
        first = (first - timedelta(days=1)).replace(day=1)
        months.append(first)
    return months[::-1]


def demo_statements(today: date) -> dict[str, str]:
    bank: list[tuple[date, str, str]] = []
    card: list[tuple[date, str, str, str]] = []
    savings: list[tuple[date, str, str, str]] = []
    bills = ["412.60", "388.15", "451.90", "436.25"]
    groceries = ["84.12", "91.37", "78.05", "96.48"]

    for i, month in enumerate(_months(today, 4)):

        def on(day: int, month: date = month) -> date:
            return month.replace(day=day)

        bank += [
            (on(1), "[CW]E TRANSFER RENT", "-850.0"),
            (on(2), "[DN]CAMPUS TECH PAYROLL", "1180.0"),
            (on(4), "[CW]TELUS MOBILITY", "-45.0"),
            (on(5), "[CW]TRANSFER TO CIBC SAVINGS", "-200.0"),
            (on(9), "[PR]CAMPUS GROCERY #12", f"-{groceries[i]}"),
            (on(12), "[CW]CIBC CARD BILL PAYMENT", f"-{bills[i]}"),
            (on(16), "[DN]CAMPUS TECH PAYROLL", "1180.0"),
            (on(20), "[IB]ATM WITHDRAWAL", "-60.0"),
        ]
        if i >= 1:
            bank.append((on(14), "[CW]E TRANSFER SAM", "-40.0"))
        if i == 2:
            # A friend paying back the exact price of dinner. Not your own money.
            bank.append((on(8), "[DN]E TRANSFER FROM ALEX", "31.40"))
        savings += [(on(6), "TRANSFER FROM BMO", "", "200.00"), (on(28), "INTEREST", "", "1.85")]
        card += [
            (on(2), "CORNER COFFEE", "4.25", ""),
            (on(2), "CORNER COFFEE", "4.25", ""),
            (on(3), "MOVIE STREAMING CO", "20.99" if i == 3 else "16.99", ""),
            (on(6), "NOODLE HOUSE", f"{23 + 4 * i}.40", ""),
            (on(7), "RIVER VALLEY GYM", "39.00", ""),
            (on(8), "CITY TRANSIT", "35.00", ""),
            (on(11), f"SUPERSTORE #{150 + i}", f"{102 + 7 * i}.18", ""),
            (on(13), "PAYMENT THANK YOU", "", bills[i]),
            (on(15), "CORNER COFFEE", "5.10", ""),
            (on(18), "PIZZA NIGHT", f"{31 - 2 * i}.75", ""),
            (on(21), "MUSIC STREAMING CO", "11.99", ""),
            (on(24), "BOOKSTORE", f"{28 + 9 * i}.00", ""),
        ]
        if i == 2:
            # One transfer out and two equal ones in: too close to call.
            bank.append((on(18), "[CW]INTERNET TRANSFER", "-150.0"))
            savings.append((on(18), "INTERNET TRANSFER", "", "150.00"))
            card.append((on(18), "ONLINE PAYMENT", "", "150.00"))
            card += [
                (on(10), "SHOE STORE", "89.99", ""),
                (on(17), "SHOE STORE REFUND", "", "89.99"),
            ]

    preamble = "Following data is valid as of 20260101000000\n\n\n"
    header = "First Bank Card,Transaction Type,Date Posted, Transaction Amount,Description\n\n"
    bank_text = "".join(
        f"'0000000000000000',{'DEBIT' if amount[0] == '-' else 'CREDIT'},"
        f"{day:%Y%m%d},{amount},{text}\n"
        for day, text, amount in bank
        if day <= today
    )

    def cibc(rows: list[tuple[date, str, str, str]], extra: str = "") -> str:
        return "".join(f"{d},{text},{o},{i}{extra}\n" for d, text, o, i in rows if d <= today)

    return {
        "bmo": preamble + header + bank_text,
        "card": cibc(card, f",{CARD}"),
        "savings": cibc(savings),
    }


def load_demo(db: Session, user: User, today: date) -> None:
    files = demo_statements(today)
    for key, name, kind, csv_format in (
        ("bmo", "BMO chequing", "chequing", "bmo_bank_account"),
        ("card", "CIBC credit card", "credit_card", "cibc"),
        ("savings", "CIBC savings", "savings", "cibc"),
    ):
        bank = "bmo" if key == "bmo" else "cibc"
        account = Account(user_id=user.id, name=name, kind=kind, currency="CAD", bank=bank)
        db.add(account)
        db.flush()
        import_csv(db, account, files[key].encode(), f"demo_{key}.csv", csv_format)

    # One goal follows the savings account (the last one added), one is by hand.
    start = _months(today, 4)[0] - timedelta(days=1)
    by = (today.replace(day=1) + timedelta(days=5 * 31)).replace(day=1)
    for name, target, saved, account_id, target_date in (
        ("Summer trip", "2500", "640", account.id, by),
        ("New laptop", "1800", "450", None, None),
    ):
        db.add(
            Goal(
                user_id=user.id,
                account_id=account_id,
                name=name,
                currency="CAD",
                target=Decimal(target),
                target_date=target_date,
                saved=Decimal(saved),
                saved_on=start,
            )
        )
