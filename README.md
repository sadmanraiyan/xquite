# XquitE

**Your finances, finally in sync. Every dollar counted once.** See what you really spent across all your bank accounts.

If you pay a $500 credit card bill from chequing, most trackers count it twice: once for the purchases and once for the payment. XquitE finds money that only moved between your own accounts and leaves it out.

## What it does

- Imports BMO, CIBC, TD, RBC, Scotiabank and Amex statements, and skips transactions it already has
- Matches transfers between your accounts, and asks you when it isn't sure
- Shows the month as a sum: everything that left, minus transfers, refunds and anything still waiting for your answer
- Sorts spending into categories, and learns when you correct one
- Finds charges that repeat every month or year, and price increases
- Tracks savings goals, and can follow a savings account so they update with each statement
- Has light, dark and easier to read modes
- Has a demo that opens in one click, with made up statements

## Run it

You need Python 3.13, Node 22 and Docker.

**1. The API** (first terminal)

```bash
cd backend
cp .env.example .env        # then fill in JWT_SECRET, the file says how
docker compose up -d --wait db
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

**2. The app** (second terminal)

```bash
cd app
npm install
npm run web
```

Open http://localhost:8081 and press **Try the demo**. To use the import yourself, create an account and upload the files in `sample_data/`.

**On your iPhone:** start the API with `uvicorn app.main:app --reload --host 0.0.0.0`, run `npm start` in `app/`, and open it in Expo Go. Your phone and computer need the same wifi. Use the sample data for this, because the connection isn't encrypted.

**As one server:** `docker compose up --build`, then open http://localhost:8000.

**Online:** `render.yaml` sets up a public demo on Render. Paste in a Postgres link as `DATABASE_URL`. Sign ups are off there, so nobody leaves real bank data on it.

## Test it

```bash
cd backend && pytest && ruff check .
cd app && npm run typecheck && npm run lint
```

## Back it up

```bash
docker compose exec -T db pg_dump -U countonce -Fc countonce > xquite.dump
docker compose exec db createdb -U countonce restored
docker compose exec -T db pg_restore -U countonce -d restored --exit-on-error < xquite.dump
```

This restores into a second database, so you can check it before trusting it. A backup holds real transactions, so keep it as safe as your statements.

## Where things are

| Folder | What's in it |
|---|---|
| `backend/app/services/matcher.py` | Finds transfers. Knows nothing about the database or the web |
| `backend/app/services/ledger.py` | Decides what each transaction means for the totals |
| `backend/app/services/csv_formats.py` | One entry per bank layout |
| `backend/app/services/importer.py` | Saves statements without duplicates |
| `backend/app/services/recurring.py` | Finds repeating charges |
| `backend/app/routers/` | The API |
| `app/src/app/` | One file per screen |

## How it works

- **Signs:** every bank's file is converted so money out is negative.
- **Money:** `NUMERIC` in the database and `Decimal` in Python, so there are no float rounding errors.
- **Duplicates:** for each identical transaction, keep the highest count found in any one file. Two real coffees stay as two, even if the statement is uploaded twice.
- **Transfers:** a pair must have equal and opposite amounts, the same currency, different accounts and dates within 5 days. Then it is scored on wording, date gap and account kinds. It only matches if each side is the other's clear favourite. Close calls and e transfers go to the user, and a route they confirm once is matched automatically after that.
- **Totals:** `all out - matched transfers - moved to accounts not added - waiting - refunds = spent`, always. The tests check it.
- **Goals:** bank files rarely say your balance, so you type it once. After that day, the statements move it. One account can only fill one goal.
- **Card numbers:** bank files include them, but they are dropped before anything is saved.
- **Logs:** searches, descriptions and amounts are kept out of the server log.
- **Privacy:** every query is limited to the logged in user, and deleting your account deletes everything you uploaded. One test calls every endpoint as a stranger, and fails if a new endpoint isn't covered.

## Known limits

- RBC can put every account in one file. Download one account at a time. A card that was replaced mid file counts as two accounts.
- Amex changes its columns by country. The layout here covers Date, Description and Amount with charges as positive.
- Matching is one to one. Split payments and transfers with a fee taken out are not matched.
- E transfers are never matched without asking the first time, because they could be from a friend.
- If a bank changes a description between two exports, the row counts as new.
- The login limit is kept in memory, so it only works with one server. Behind a hosting proxy, set uvicorn's `--forwarded-allow-ips` so it sees real addresses.
- Data isn't encrypted inside the database. Host it on an encrypted disk.
- Before real users: use HTTPS, add email verification and password reset, and get privacy advice.

Keep real statements in `private_data/`, which git ignores.
