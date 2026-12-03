# Tallyhand

Invoicing for US freelancers and small businesses.

Each Tallyhand account is a business. Its team signs in, keeps a list of
clients and a catalog of products and services, and sends invoices to clients
anywhere in the US. Businesses that want to create invoices from their own
systems (a booking tool, a storefront, a CRM) use the JSON API with a
per-business API key.

Current scope:

- Email/password sign-in, one business per user
- Dashboard: outstanding, overdue and paid-this-month totals, recent invoices
- Clients and catalog items (product, service, digital)
- Invoices with line items, an optional discount (percent or fixed amount) and
  an optional ship-to / service-location address
- Invoice lifecycle: draft → sent → paid, with automatic overdue status and void
- Payments are recorded manually ("Record payment"), including partial payments
- Printable invoice page (use the browser's "Save as PDF")
- JSON API under `/api/v1`

## Stack

Python 3.11+, FastAPI, SQLAlchemy 2 on SQLite, Jinja2 templates with a small
amount of vanilla JS, pytest, ruff.

All money is stored and calculated as integer cents. Quantities and discount
percentages are `Decimal`. Floats are never used for amounts.

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
cp .env.example .env            # optional; defaults work for local dev
.venv/bin/python -m scripts.seed
```

Or with make: `make install seed`.

`python -m scripts.seed --reset` drops all tables and reseeds. Seed dates are
relative to today, so there is always a mix of current, overdue and recently
paid invoices.

## Running

```bash
.venv/bin/uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000. Interactive API docs are at
http://127.0.0.1:8000/api/docs.

### Seeded accounts

All seeded users share the password `tallyhand123`.

| Business | Users | API key |
| --- | --- | --- |
| Northbeam Studio (Portland, OR) — design and web studio | `maya@northbeamstudio.com`, `sam@northbeamstudio.com` | `th_nb_7Qm4Xc2LpR9vKs8T3wYeA1` |
| Copperline Supply Co. (Austin, TX) — café equipment and installation | `luis@copperlinesupply.com` | `th_cl_Hf6Jd1NzB5gWq0Ua4ErY2` |

Between them: 13 clients in CA, TX, NY, WA, IL, FL, CO, OR, TN, MA, GA, AZ and
NC; 11 catalog items; 25 invoices across every status.

## Tests and linting

```bash
.venv/bin/pytest
.venv/bin/ruff check . && .venv/bin/ruff format --check .
```

(`make test`, `make lint`.) Tests run against an in-memory SQLite database and
never touch `tallyhand.db`.

## Project layout

```
app/
  main.py            app factory, middleware, error handling
  config.py          settings from environment / .env
  db.py              engine, session factory, get_db dependency
  models.py          SQLAlchemy models (Business, User, Client, Item, Invoice, InvoiceLine, Payment)
  deps.py            current user / business, API key auth
  security.py        password hashing, API key generation
  forms.py           HTML form parsing and validation
  web.py             Jinja2 environment, filters, flash messages
  us_states.py       state codes for address fields
  services/
    totals.py        the one place invoice amounts are calculated
    invoices.py      create / edit / send / record payment / void, overdue refresh
    numbering.py     per-business invoice numbers
    money.py         parsing and formatting cents
    reporting.py     dashboard figures
  routes/            HTML routes (auth, dashboard, clients, items, invoices, settings)
  api/
    v1.py            JSON API routes
    schemas.py       pydantic request/response models
  templates/         Jinja2 templates
  static/            CSS and the invoice editor script
scripts/seed.py      development data
tests/
```

### How invoice totals work

`app/services/totals.py` is used by the invoice pages, the live totals preview
in the editor, the printable invoice and the API, so the numbers always agree.

1. Line amount = quantity × unit price, rounded half-up to the cent.
2. Subtotal = sum of line amounts.
3. Discount = percent of subtotal (rounded half-up) or a fixed amount, capped
   at the subtotal.
4. Total = subtotal − discount.
5. Balance due = total − recorded payments.

### Invoice statuses

| Status | Meaning |
| --- | --- |
| `draft` | Editable, not yet sent. Can be deleted. |
| `sent` | Marked as sent. Still editable until a payment is recorded. |
| `overdue` | Sent and past its due date. Set automatically. |
| `paid` | Payments cover the full total. |
| `void` | Cancelled. Kept for the record; can't be paid or edited. |

Invoice numbers are `<prefix><sequence>` (e.g. `NB-1041`), unique per business.
Prefix and next number are set under Settings.

## API

All endpoints require a business API key, sent as `Authorization: Bearer <key>`
(or `X-API-Key: <key>`). Keys are generated under Settings → API access; only a
hash is stored. Money fields are integer cents.

| Method | Path | |
| --- | --- | --- |
| GET | `/api/v1/clients` | List clients |
| POST | `/api/v1/clients` | Create a client |
| GET | `/api/v1/clients/{id}` | Get a client |
| GET | `/api/v1/invoices` | List invoices (`status`, `client_id`, `limit`, `offset`) |
| POST | `/api/v1/invoices` | Create a draft invoice |
| GET | `/api/v1/invoices/{id}` | Get an invoice with lines, totals and payments |
| POST | `/api/v1/invoices/{id}/send` | Mark as sent |
| POST | `/api/v1/invoices/{id}/payments` | Record a payment |

Create an invoice:

```bash
curl -s http://127.0.0.1:8000/api/v1/invoices \
  -H "Authorization: Bearer th_nb_7Qm4Xc2LpR9vKs8T3wYeA1" \
  -H "Content-Type: application/json" \
  -d '{
        "client_id": 1,
        "discount_percent": "10",
        "lines": [
          {"item_id": 2, "quantity": "6"},
          {"description": "Rush turnaround", "unit_price_cents": 25000}
        ]
      }'
```

Lines that reference a catalog `item_id` default their description and unit
price from the item. `due_date` defaults to the business's payment terms.
Response:

```json
{
  "id": 26,
  "number": "NB-1056",
  "status": "draft",
  "subtotal_cents": 112000,
  "discount_cents": 11200,
  "total_cents": 100800,
  "amount_paid_cents": 0,
  "balance_due_cents": 100800,
  "lines": [ ... ],
  ...
}
```

Errors use standard status codes: `401` bad or missing key, `404` not found (or
belongs to another business), `409` invalid status change, `422` validation.
