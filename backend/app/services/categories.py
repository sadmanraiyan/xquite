"""Sorts spending into categories with simple keyword rules.

The first match wins, so put specific words above general ones. The user's own
corrections (MerchantRule) always beat these.
"""

import re

CATEGORIES = [
    "groceries",
    "eating_out",
    "housing",
    "bills",
    "transport",
    "shopping",
    "subscriptions",
    "fun",
    "health",
    "education",
    "cash",
    "fees",
    "other",
]

_KEYWORDS: list[tuple[str, str]] = [
    (
        "subscriptions",
        "NETFLIX|SPOTIFY|DISNEY|CRAVE|ICLOUD|APPLE COM BILL|YOUTUBE|PATREON"
        "|STREAMING|OPENAI|CLAUDE|GYM|FITNESS|MEMBERSHIP",
    ),
    (
        "eating_out",
        "COFFEE|CAFE|TIM HORTONS|STARBUCKS|MCDONALD|SUBWAY|A W|PIZZA|SUSHI|NOODLE"
        "|RESTAURANT|GRILL|DOORDASH|SKIPTHEDISHES|SKIP|UBER EATS|UBEREATS|BAKERY|BAR|PUB",
    ),
    (
        "groceries",
        "GROCERY|GROCERIES|SUPERSTORE|SAFEWAY|SAVE ON FOODS|SOBEYS|NO FRILLS"
        "|FRESHCO|LOBLAWS|METRO|WHOLESALE|COSTCO|SUPERMARKET|T T|WALMART|FOODS",
    ),
    (
        "transport",
        "UBER|LYFT|TRANSIT|ETS|TTC|TRANSLINK|PARKING|PETRO|ESSO|SHELL|HUSKY|GAS"
        "|FUEL|AIR CANADA|WESTJET|VIA RAIL",
    ),
    ("housing", "RENT|MORTGAGE|PROPERTY|CONDO|LEASE"),
    (
        "bills",
        "HYDRO|EPCOR|ENMAX|ENERGY|TELUS|ROGERS|BELL|FIDO|KOODO|FREEDOM|SHAW"
        "|PHONE|INSURANCE|UTILITY|UTILITIES",
    ),
    ("health", "PHARMACY|DRUG MART|SHOPPERS|REXALL|DENTAL|DENTIST|CLINIC|OPTICAL|PHYSIO"),
    ("education", "UNIVERSITY|TUITION|BOOKSTORE|COLLEGE|UDEMY|COURSERA"),
    ("fun", "CINEPLEX|CINEMA|STEAM|PLAYSTATION|XBOX|NINTENDO|TICKETMASTER|THEATRE|CONCERT"),
    ("cash", "ATM|ABM|CASH WITHDRAWAL"),
    ("fees", "FEE|FEES|INTEREST CHARGE|SERVICE CHARGE|OVERDRAFT"),
    (
        "shopping",
        "AMAZON|AMZN|WINNERS|IKEA|BEST BUY|CANADIAN TIRE|DOLLARAMA|SHOE|CLOTHING"
        "|STORE|SHOP|UNIQLO|ZARA",
    ),
]
_RULES = [(name, re.compile(rf"\b(?:{words})\b")) for name, words in _KEYWORDS]


# BMO puts a code like [CW] in front. Scotiabank starts with how you paid, then
# says who. People only need the who.
_PREFIX = re.compile(
    r"^(\[[A-Z]{2}\]\s*|(?:pos purchase|point of sale purchase|withdrawal|deposit)\s+)(?=\S)",
    re.IGNORECASE,
)


def display_name(description: str) -> str:
    return _PREFIX.sub("", description).strip()


def merchant_key(description: str) -> str:
    """'TIM HORTONS #284' and 'TIM HORTONS #91' both become 'TIM HORTONS'."""
    name = display_name(description).upper()
    # TD ends e transfers with a random code like ***k7W.
    name = re.sub(r"\*{2,}\w*", " ", name).strip() or name
    words = re.sub(r"[^\w\s]|_", " ", name).split()
    kept = [word for word in words if not any(char.isdigit() for char in word)]
    return " ".join(kept or words) or name


# Names that only ever mean paying someone else, even next to "payment" or
# "transfer". A card or bank in the name means it could be your own account.
_BILLS = re.compile(
    r"\b(RENT|MORTGAGE|CONDO|HYDRO|EPCOR|ENMAX|TELUS|ROGERS|BELL|FIDO|KOODO|FREEDOM|SHAW"
    r"|INSURANCE|UTILITY|UTILITIES|UNIVERSITY|TUITION)\b"
)
_OWN_ACCOUNTS = re.compile(
    r"\b(CARD|VISA|MASTERCARD|MC|AMEX|AMERICAN EXPRESS|BANK|SAVINGS|CHEQUING|LOAN|LOC)\b"
)
_VAGUE = {"E", "TRANSFER", "ETRANSFER", "PAYMENT", "INTERNET", "ONLINE", "INTERAC", "BILL"}
_VAGUE |= {"TO", "FROM", "IN", "OUT", "SENT", "RECEIVED", "THANK", "YOU", "THE", "BANKING"}
_VAGUE |= {"TFR", "TRF", "PYMT", "PMT", "SEND", "FREE", "WITHDRAWAL", "DEPOSIT", "PTS", "SSV"}
_VAGUE |= {"PAIEMENT", "VIREMENT", "MERCI"}


def is_named_bill(merchant: str) -> bool:
    return bool(_BILLS.search(merchant)) and not _OWN_ACCOUNTS.search(merchant)


def is_shop(merchant: str, category: str) -> bool:
    """A place we recognise, like a restaurant. Not cash, and not a store's card."""
    return category not in ("other", "cash") and not _OWN_ACCOUNTS.search(merchant)


def is_specific(merchant: str) -> bool:
    """'E TRANSFER SAM' names someone. 'INTERNET TRANSFER' could be anything."""
    return bool(set(merchant.split()) - _VAGUE)


def guess_category(merchant: str) -> str:
    return next((name for name, pattern in _RULES if pattern.search(merchant)), "other")
