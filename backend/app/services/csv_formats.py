"""Turns different bank CSV layouts into one clean shape.

To support a new bank, add one entry to FORMATS. No other code changes.
Columns are header names, or positions (0, 1, 2...) if the file has no header.
"""

import csv
import io
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

Column = str | int
HEADER_SEARCH_LINES = 15  # some banks put text above the header
MAX_AMOUNT = Decimal("999999999999.99")  # what NUMERIC(14, 2) can hold


class CsvError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class CsvFormat:
    date: Column
    # Several columns are joined with a space.
    description: tuple[Column, ...]
    date_patterns: tuple[str, ...] = ("%Y-%m-%d",)
    has_header: bool = True
    # Where the money is. Pick one of these three ways.
    amount: Column | None = None
    amount_by_currency: dict[str, Column] = field(default_factory=dict)
    money_out: Column | None = None
    money_in: Column | None = None
    # Some card files list purchases as positive. True flips them.
    flip_sign: bool = False
    # A column that says Debit or Credit. It decides the sign by itself.
    direction: Column | None = None
    # A column that must be the same on every row, so accounts never get mixed.
    single_account: Column | None = None
    # Rows to leave out, like pending ones that can still change.
    skip_pending: Column | None = None  # may be missing from the file

    def money_columns(self, currency: str) -> list[Column]:
        if self.amount_by_currency:
            column = self.amount_by_currency.get(currency)
            if column is None:
                raise CsvError([f"This bank's files don't have {currency} amounts"])
            return [column]
        return [c for c in (self.amount, self.money_out, self.money_in) if c is not None]


@dataclass(frozen=True)
class ParsedRow:
    posted_on: date
    description: str
    amount: Decimal
    raw: list[str]


FORMATS: dict[str, CsvFormat] = {
    # Two lines of text, then: First Bank Card, Transaction Type, Date Posted,
    # Transaction Amount, Description. Money out is already negative.
    "bmo_bank_account": CsvFormat(
        date="Date Posted",
        description=("Description",),
        amount="Transaction Amount",
        date_patterns=("%Y%m%d",),
    ),
    # A line of text, then: Item #, Card #, Transaction Date, Posting Date,
    # Transaction Amount, Description. Purchases are positive.
    "bmo_credit_card": CsvFormat(
        date="Posting Date",
        description=("Description",),
        amount="Transaction Amount",
        date_patterns=("%Y%m%d",),
        flip_sign=True,
    ),
    # No header: date, description, money out, money in. Card files add a
    # fifth column with the card number, which we ignore.
    "cibc": CsvFormat(date=0, description=(1,), money_out=2, money_in=3, has_header=False),
    # No header: date, description, money out, money in, balance. Bank accounts
    # and cards look the same.
    "td": CsvFormat(
        date=0,
        description=(1,),
        money_out=2,
        money_in=3,
        date_patterns=("%m/%d/%Y",),
        has_header=False,
    ),
    # Account Type, Account Number, Transaction Date, Cheque Number,
    # Description 1, Description 2, CAD$, USD$. Money out is negative, for cards
    # as well. One download can hold every account the person has.
    "rbc": CsvFormat(
        date="Transaction Date",
        description=("Description 1", "Description 2"),
        amount_by_currency={"CAD": "CAD$", "USD": "USD$"},
        date_patterns=("%m/%d/%Y",),
        single_account="Account Number",
    ),
    # Filter, Date, Description, Sub-description, Type of Transaction, Amount.
    # Cards add Status. Bank accounts show debits as negative and cards show
    # them as positive, so we go by the Debit or Credit column.
    "scotiabank": CsvFormat(
        date="Date",
        description=("Description", "Sub-description"),
        amount="Amount",
        direction="Type of Transaction",
        skip_pending="Status",
    ),
    # Date, Description, Amount, plus others that vary. Charges are positive.
    # Dates come as 12/31/2026 or 31 Dec. 2026. Don't add 2026-12-31 here: it is
    # what stops a Scotiabank file being read as Amex, with every sign backwards.
    "amex": CsvFormat(
        date="Date",
        description=("Description",),
        amount="Amount",
        date_patterns=("%m/%d/%Y", "%d %b %Y", "%d %B %Y"),
        flip_sign=True,
    ),
    # Date, Description, Amount with money out negative. For any other bank.
    "simple": CsvFormat(date="Date", description=("Description",), amount="Amount"),
}


def parse_money(text: str) -> Decimal:
    """'$1,234.50' and '(20.00)' are both valid. Parentheses mean negative."""
    cleaned = text.strip().replace("$", "").replace(",", "").replace(" ", "")
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = "-" + cleaned[1:-1]
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        raise ValueError(f"'{text}' is not an amount") from None
    if not value.is_finite() or abs(value) > MAX_AMOUNT:
        raise ValueError(f"'{text}' is not a usable amount")
    if value != value.quantize(Decimal("0.01")):
        raise ValueError(f"'{text}' has more than 2 decimal places")
    return value.quantize(Decimal("0.01"))


def parse_date(text: str, patterns: tuple[str, ...]) -> date:
    cleaned = " ".join(text.replace(".", " ").replace("Sept ", "Sep ").split())
    for pattern in patterns:
        try:
            return datetime.strptime(cleaned, pattern).date()
        except ValueError:
            continue
    raise ValueError(f"'{text}' is not a valid date")


def _row_amount(cell, spec: CsvFormat, columns: list[Column]) -> Decimal:
    if spec.money_out is not None:
        out_text, in_text = cell(spec.money_out), cell(spec.money_in)
        if bool(out_text) == bool(in_text):
            raise ValueError("needs exactly one of money out or money in")
        # No abs() here: a negative "money out" is a reversal, so it comes back in.
        return -parse_money(out_text) if out_text else parse_money(in_text)

    text = cell(columns[0])
    if not text and spec.amount_by_currency:
        raise ValueError(f"has no {columns[0]} amount. Is this account in another currency?")
    value = parse_money(text)
    if spec.direction is not None:
        word = cell(spec.direction).lower()
        if word not in ("debit", "credit"):
            raise ValueError(f"'{word}' should be Debit or Credit")
        return -abs(value) if word == "debit" else abs(value)
    return -value if spec.flip_sign else value


def _read_text(content: bytes) -> str:
    # The first bytes of new and old Excel files.
    if content.startswith((b"PK\x03\x04", b"\xd0\xcf\x11\xe0")):
        raise CsvError(["This looks like an Excel file. Download it again and pick CSV."])
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Older Windows text. RBC uses it for French accents.
        return content.decode("cp1252", errors="replace")


def parse_csv(content: bytes, spec: CsvFormat, currency: str = "CAD") -> list[ParsedRow]:
    """Reads the whole file or raises. We never import half a statement."""
    money = spec.money_columns(currency)
    text = _read_text(content)
    try:
        lines = [
            (number, row)
            for number, row in enumerate(csv.reader(io.StringIO(text, newline="")), start=1)
            if any(value.strip() for value in row)
        ]
    except csv.Error as error:
        raise CsvError([f"File is not a valid CSV: {error}"]) from None

    kept = [spec.date, *spec.description, *money]
    if spec.direction is not None:
        kept.append(spec.direction)
    # Needed to read the file, but never saved.
    needed = kept + ([spec.single_account] if spec.single_account is not None else [])
    mismatch = "This file doesn't match the bank you picked. "

    positions: dict[str, int] = {}
    if spec.has_header:
        names = {column.lower() for column in needed}
        for i, (_, row) in enumerate(lines[:HEADER_SEARCH_LINES]):
            found = {name.strip().lower(): spot for spot, name in enumerate(row)}
            if names <= found.keys():
                positions, lines = found, lines[i + 1 :]
                break
        else:
            raise CsvError([f"{mismatch}It should have these columns: {', '.join(needed)}."])
    elif lines and lines[0][1][0].strip().lower().endswith("date"):
        lines.pop(0)  # sometimes there is a header after all

    def cell_of(row: list[str], column: Column) -> str:
        index = column if isinstance(column, int) else positions[column.lower()]
        if index >= len(row):
            raise ValueError("has too few columns")
        return row[index].strip()

    if spec.skip_pending is not None and str(spec.skip_pending).lower() in positions:
        spot = positions[str(spec.skip_pending).lower()]
        lines = [
            (n, row)
            for n, row in lines
            if spot >= len(row) or row[spot].strip().lower() != "pending"
        ]
    if not lines:
        raise CsvError(["File has no transactions"])

    parsed, problems, accounts, bad_dates = [], [], set(), 0
    for number, row in lines:

        def cell(column: Column, row: list[str] = row) -> str:
            return cell_of(row, column)

        try:
            if "\x00" in "".join(row):
                raise ValueError("contains an invalid character")
            try:
                posted_on = parse_date(cell(spec.date), spec.date_patterns)
            except ValueError:
                bad_dates += 1
                raise
            description = " ".join(" ".join(cell(c) for c in spec.description).split())
            if not description or len(description) > 500:
                raise ValueError("needs a description of 1 to 500 characters")
            amount = _row_amount(cell, spec, money)
            if spec.single_account is not None:
                accounts.add(cell(spec.single_account))
            # Only keep the columns we use, so card numbers are never saved.
            if amount:  # a waived fee of $0.00 isn't worth keeping
                parsed.append(ParsedRow(posted_on, description, amount, [cell(c) for c in kept]))
        except ValueError as error:
            problems.append(f"Row {number}: {error}")

    if bad_dates == len(lines):
        example = date(2026, 12, 31).strftime(spec.date_patterns[0])
        raise CsvError([f"{mismatch}Its dates should look like {example}."])
    if problems and not parsed and not spec.has_header:
        # Without a header, the rows are the only clue that it's the wrong bank.
        raise CsvError([f"{mismatch}{problems[0]}."])
    if problems:
        raise CsvError(problems[:20])
    if len(accounts) > 1:
        raise CsvError(
            [f"This file has {len(accounts)} accounts in it. Download one account at a time."]
        )
    if not parsed:
        raise CsvError(["File has no transactions"])
    return parsed
