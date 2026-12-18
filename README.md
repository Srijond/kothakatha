# KothaKhata (কথাখাতা)

WhatsApp voice/text → ledger → web dashboard, for wholesale yarn traders. Bangla and English.
AI only reads the message. Python and PostgreSQL do all the maths, and nothing is posted before someone taps Confirm.

## Start (macOS, no Docker)

Needs Python 3.12, [uv](https://docs.astral.sh/uv/), Node 20+, PostgreSQL 16+, and Pango for PDFs (`brew install pango`).

```bash
createdb kothakhata && createdb kothakhata_test
cp .env.example .env            # then set JWT_SECRET: openssl rand -hex 32
cd backend && uv sync && uv run alembic upgrade head && uv run python -m app.seed
cd ../frontend && npm install
cd .. && ./start.sh             # http://localhost:3010
```

API docs: http://localhost:8010/docs. `uv run python -m app.seed --reset` **deletes all data** and seeds again.

## Demo logins (password `demo1234`)

| Role | Mobile | Can do |
|---|---|---|
| Super Admin | 01700000000 | Create companies, turn them on/off, reset an owner's password. Cannot see company accounts |
| Owner | 01711000001 | Everything in their company |
| Manager | 01819000002 | Sales, payments, reports. Above the limit, the owner must approve |
| Godown Keeper | 01911000003 | Stock-in and stock check. Never sees money |

Change these before any real use.

## Test WhatsApp without Meta

`WHATSAPP_MODE=mock` is the default. Log in as Owner, open **WhatsApp test**, choose a sender, type, and tap the buttons.
It runs the same code as the real webhook. Try:

- `Fatullah-r Rifat-ke Badsha 30 combed 20 bag, dor 338, 15 din baki, 2 lakh cash jama` → ৳6,76,000 bill, ৳4,76,000 due
- `রিফাত ৫০ হাজার টাকা জমা দিছে বিকাশে`
- `Karim ke Envoy 26 combed 5 bag na sorry 8 bag dor 330 ponero din baki` → 8 bags
- `Rifat-er baki koto?` · `Badsha 30 stock koto?` · `Square 30 carded 50 bag asche`

Send the first one as Manager to see owner approval.

Without `GEMINI_API_KEY`, a simple keyword reader handles typed text only. It covers phrases like those above, not free speech.
**Voice, and reliable text reading, need `GEMINI_API_KEY` in `.env`.** With a key, message text/audio and the customer and product names are sent to Google.

## Go live with Meta

1. In Meta for Developers, create a Business app with WhatsApp. Copy the phone number ID, a permanent access token, and the app secret.
2. Fill every `META_*` value in `.env`. Choose any long random `META_WEBHOOK_VERIFY_TOKEN`.
3. Put the API on public HTTPS. Set `PUBLIC_BASE_URL`, `FRONTEND_ORIGIN`, `COOKIE_SECURE=true`, and `WHATSAPP_MODE=live`.
4. In Meta, set the webhook to `<PUBLIC_BASE_URL>/api/v1/webhooks/whatsapp`, use the same verify token, and subscribe to `messages`.
5. Create these Utility templates in Bangla (`bn`) and English (`en`):
   - `payment_reminder`: 4 body variables: customer, company, balance, overdue amount.
   - `approval_request`: 2 body variables: sender, entry details. Two quick-reply buttons: Approve, Reject.

   Meta allows free messages only within 24 hours of a person's last message. After that, the app uses these templates.

## Scheduled jobs

The evening digest runs inside the API at the time in Settings. Customer reminders are never automatic; use the button or cron:

```bash
0 10 * * * curl -fsS -X POST -H "X-Job-Secret: $JOB_SECRET" http://localhost:8010/api/v1/jobs/send-reminders
```

A customer gets at most one scheduled reminder a day.

## Accounting rules

- Remaining (baki) = ledger debits − credits. The opening balance is itself a ledger entry, so it is never added twice.
- Ledger rows cannot be edited or deleted; a database trigger blocks it. Corrections are reversal entries.
- Separate payments settle the oldest due date first. Overdue and aging use that.
- Vouchers are numbered when posted. Stock can never go below zero.

## Tests

```bash
cd backend && uv run pytest      # uses kothakhata_test only
cd frontend && npm run typecheck && npm run build
```

Layout: `backend/app/services` holds the logic (accounting, importer, reports, pdf, parser, pipeline, whatsapp, jobs), `backend/app/api` the routes, `frontend/app` the pages, `frontend/locales` the wording.
Redis is optional and unused: PostgreSQL enforces webhook idempotency.
