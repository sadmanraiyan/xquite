from datetime import date
from decimal import Decimal

import pytest

from app.services.csv_formats import FORMATS, CsvError, parse_csv, parse_money

HEADER = "Date,Description,Amount\n"
COFFEE = "2026-12-01,COFFEE,-3.00\n"


# ---------- signs: money out always ends up negative ----------


BMO_BANK = """Following data is valid as of 20261215120000 (Year/Month/Day/Hour/Minute/Second)


First Bank Card,Transaction Type,Date Posted, Transaction Amount,Description


'0000000000000000',DEBIT,20261201,-50.0,[DN]FOOD              
'0000000000000000',CREDIT,20261202,500.0,[CW]PAYMENT           
"""
BMO_CARD = """Following data is valid as of 20261215120000:

Item #,Card #,Transaction Date,Posting Date,Transaction Amount,Description
1,'0000000000000000',20261130,20261201,50.0,FOOD
2,'0000000000000000',20261202,20261202,-500.0,PAYMENT
"""
CIBC_BANK = "2026-12-01,FOOD,50.00,\n2026-12-02,PAYMENT,,500.00\n"
CIBC_CARD = "2026-12-01,FOOD,50.00,,0000********0000\n2026-12-02,PAYMENT,,500.00,0000********0000\n"


TD = "12/01/2026,FOOD,50.00,,950.00\n12/02/2026,PAYMENT,,500.00,1450.00\n"
RBC_HEADER = (
    '"Account Type","Account Number","Transaction Date","Cheque Number",'
    '"Description 1","Description 2","CAD$","USD$"\n'
)
RBC = RBC_HEADER + (
    'Visa,0000000000000000,12/1/2026,,"FOOD",,-50.00,\n'
    'Visa,0000000000000000,12/2/2026,,"PAYMENT",,500.00,\n'
)
SCOTIA_BANK = """\ufeffFilter,Date,Description,Sub-description,Type of Transaction,Amount,Balance
"December 2026","2026-12-01","FOOD","","Debit","-50.00","950.00"
"","2026-12-01","service charge","Monthly fee waived ","Debit","0.00","950.00"
"","2026-12-02","PAYMENT","","Credit","500.00","1450.00"
"""
# The real file also has a card number column.
SCOTIA_CARD = """\ufeffFilter,Date,Description,Sub-description,Status,Type of Transaction,Amount
"December 2026","2026-12-03","PENDING","","pending","Debit","31.00"
"","2026-12-01","FOOD","","posted","Debit","50.00"
"","2026-12-02","PAYMENT","","posted","Credit","-500.00"
"""
AMEX = """Date,Description,Card Member,Account #,Amount
12/01/2026,FOOD,SAM,-00000,50.00
12/02/2026,PAYMENT,SAM,-00000,-500.00
"""
AMEX_WORDS = """Transaction Details

Date,Date Processed,Description,Amount
1 Dec. 2026,2 Dec. 2026,FOOD,$50.00
2 Dec. 2026,2 Dec. 2026,PAYMENT,-$500.00
"""


@pytest.mark.parametrize(
    ("text", "name"),
    [
        (BMO_BANK, "bmo_bank_account"),
        (BMO_CARD, "bmo_credit_card"),
        (CIBC_BANK, "cibc"),
        (CIBC_CARD, "cibc"),
        (TD, "td"),
        ("Date,Description,Debit,Credit,Balance\n" + TD, "td"),
        (RBC, "rbc"),
        (SCOTIA_BANK, "scotiabank"),
        (SCOTIA_CARD, "scotiabank"),
        (AMEX, "amex"),
        (AMEX_WORDS, "amex"),
    ],
)
def test_every_bank_ends_up_the_same(text, name):
    rows = parse_csv(text.encode(), FORMATS[name])
    assert [row.amount for row in rows] == [Decimal("-50.00"), Decimal("500.00")]
    assert [row.posted_on for row in rows] == [date(2026, 12, 1), date(2026, 12, 2)]
    assert not any("0000000" in value or "****" in value for row in rows for value in row.raw)


FILES = {
    "bmo_bank_account": BMO_BANK,
    "bmo_credit_card": BMO_CARD,
    "cibc": CIBC_CARD,
    "td": TD,
    "rbc": RBC,
    "scotiabank": SCOTIA_BANK,
    "amex": AMEX,
}


@pytest.mark.parametrize("name", FILES)
@pytest.mark.parametrize("wrong", FILES)
def test_picking_the_wrong_bank_is_refused(name, wrong):
    if name != wrong:
        with pytest.raises(CsvError) as error:
            parse_csv(FILES[name].encode(), FORMATS[wrong])
        assert "match the bank" in error.value.problems[0]


def test_rbc_files_with_several_accounts_are_refused():
    both = RBC + 'Chequing,0000-0000001,12/3/2026,,"PAY",,900.00,\n'
    with pytest.raises(CsvError, match="2 accounts"):
        parse_csv(both.encode(), FORMATS["rbc"])


def test_rbc_reads_the_column_for_the_account_currency():
    usd = RBC_HEADER + 'Chequing,1,12/1/2026,,"FOOD","TORONTO",,-20.00\n'
    (row,) = parse_csv(usd.encode(), FORMATS["rbc"], "USD")
    assert (row.amount, row.description) == (Decimal("-20.00"), "FOOD TORONTO")
    with pytest.raises(CsvError, match="another currency"):
        parse_csv(usd.encode(), FORMATS["rbc"], "CAD")


def test_french_accents_from_older_windows_files():
    (row, _) = parse_csv(RBC.replace("FOOD", "CAFÉ").encode("cp1252"), FORMATS["rbc"])
    assert row.description == "CAFÉ"


def test_excel_files_get_a_helpful_message():
    with pytest.raises(CsvError, match="pick CSV"):
        parse_csv(b"PK\x03\x04rest of the file", FORMATS["amex"])


def test_parse_money():
    assert parse_money("$1,234.50") == Decimal("1234.50")
    assert parse_money("(20.00)") == Decimal("-20.00")
    for bad in ("", "abc", "NaN", "Infinity", "1.005", "1e30"):
        with pytest.raises(ValueError):
            parse_money(bad)


# ---------- bad files ----------


@pytest.mark.parametrize(
    "text",
    [
        "",
        HEADER,
        "Date,Amount\n2026-12-01,5\n",
        HEADER + "2026-13-01,FOOD,5\n",
        HEADER + "2026-12-01,FOOD\n",
        HEADER + "2026-12-01,,5\n",
    ],
)
def test_bad_files_are_refused(text):
    with pytest.raises(CsvError):
        parse_csv(text.encode(), FORMATS["simple"])


def test_one_bad_row_means_nothing_is_saved(client, login, new_account, upload):
    me = login()
    account = new_account(me)
    reply = upload(me, account, HEADER + COFFEE + "2026-12-02,FOOD,oops\n")
    assert reply.status_code == 422
    assert "Row 3" in reply.json()["detail"][0]
    assert client.get("/transactions", headers=me).json()["items"] == []


# ---------- duplicates ----------


def test_two_real_coffees_are_both_kept(login, new_account, upload):
    me = login()
    reply = upload(me, new_account(me), HEADER + COFFEE * 2).json()
    assert (reply["rows_added"], reply["duplicates_skipped"]) == (2, 0)


def test_same_file_twice_adds_nothing(client, login, new_account, upload):
    me = login()
    account = new_account(me)
    upload(me, account, HEADER + COFFEE * 2)
    reply = upload(me, account, HEADER + COFFEE * 2).json()
    assert (reply["rows_added"], reply["duplicates_skipped"]) == (0, 2)
    assert len(client.get("/transactions", headers=me).json()["items"]) == 2


def test_two_files_with_the_same_two_purchases(client, login, new_account, upload):
    """November and December exports that both cover the first of December."""
    me = login()
    account = new_account(me)
    upload(me, account, HEADER + "2026-11-30,RENT,-850.00\n" + COFFEE * 2)
    reply = upload(me, account, HEADER + COFFEE * 2 + "2026-12-05,FOOD,-9.00\n").json()
    assert (reply["rows_added"], reply["duplicates_skipped"]) == (1, 2)
    names = [t["name"] for t in client.get("/transactions", headers=me).json()["items"]]
    assert len(names) == 4 and len(set(names)) == 3


def test_overlapping_files_keep_the_highest_count(client, login, new_account, upload):
    me = login()
    account = new_account(me)
    upload(me, account, HEADER + COFFEE * 2)
    reply = upload(me, account, HEADER + COFFEE * 3 + "2026-12-02,FOOD,-9.00\n").json()
    assert (reply["rows_added"], reply["duplicates_skipped"]) == (2, 2)
    assert len(client.get("/transactions", headers=me).json()["items"]) == 4


def test_same_purchase_in_two_accounts_is_not_a_duplicate(login, new_account, upload):
    me = login()
    for kind in ("chequing", "credit_card"):
        assert upload(me, new_account(me, kind), HEADER + COFFEE).json()["rows_added"] == 1
