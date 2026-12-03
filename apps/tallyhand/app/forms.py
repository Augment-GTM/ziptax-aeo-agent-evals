"""Parsing and validation for the HTML forms.

Each parser returns cleaned values plus a list of human-readable errors, so a
route can either persist the values or re-render the form with the input the
user typed.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Any

from starlette.datastructures import FormData

from app.models import Invoice, ItemKind
from app.services.invoices import InvoiceDraft, LineDraft, ShipTo
from app.services.money import (
    MoneyError,
    cents_to_input,
    format_quantity,
    parse_amount,
    parse_decimal,
)
from app.services.totals import line_amount_cents
from app.us_states import US_STATES

ZIP_RE = re.compile(r"^\d{5}(-\d{4})?$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
LINE_FIELD_RE = re.compile(r"^lines-(\d+)-(description|quantity|unit_price|item_id)$")

BLANK_LINE = {
    "description": "",
    "quantity": "1",
    "unit_price": "",
    "item_id": "",
    "amount_cents": 0,
}

ADDRESS_FIELDS = ("address_line1", "address_line2", "city", "state", "postal_code")


def _s(form: FormData, key: str) -> str:
    value = form.get(key, "")
    return value.strip() if isinstance(value, str) else ""


def parse_date(raw: str, label: str, errors: list[str]) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        errors.append(f"{label} is not a valid date")
        return None


def validate_address(values: dict[str, str], errors: list[str], *, required: bool) -> None:
    state = values.get("state", "").upper()
    values["state"] = state
    postal = values.get("postal_code", "")
    if required:
        if not values.get("address_line1"):
            errors.append("Street address is required")
        if not values.get("city"):
            errors.append("City is required")
    if (required or state) and state not in US_STATES:
        errors.append("Choose a US state")
    if (required or postal) and not ZIP_RE.match(postal):
        errors.append("ZIP code must look like 94107 or 94107-1234")


def parse_address(form: FormData, errors: list[str], *, required: bool = True) -> dict[str, str]:
    values = {name: _s(form, name) for name in ADDRESS_FIELDS}
    validate_address(values, errors, required=required)
    return values


def parse_client_form(form: FormData) -> tuple[dict[str, Any], list[str]]:
    errors: list[str] = []
    values: dict[str, Any] = {
        "name": _s(form, "name"),
        "contact_name": _s(form, "contact_name"),
        "email": _s(form, "email"),
        "phone": _s(form, "phone"),
    }
    if not values["name"]:
        errors.append("Client name is required")
    if values["email"] and not EMAIL_RE.match(values["email"]):
        errors.append("Enter a valid email address")
    values.update(parse_address(form, errors))
    return values, errors


def parse_item_form(form: FormData) -> tuple[dict[str, Any], list[str]]:
    errors: list[str] = []
    values: dict[str, Any] = {
        "name": _s(form, "name"),
        "description": _s(form, "description"),
        "unit_label": _s(form, "unit_label"),
        "kind": _s(form, "kind") or ItemKind.SERVICE.value,
        "unit_price": _s(form, "unit_price"),
    }
    if not values["name"]:
        errors.append("Item name is required")
    if values["kind"] not in {k.value for k in ItemKind}:
        errors.append("Choose a valid item kind")
    try:
        cents = parse_amount(values["unit_price"])
        if cents is not None and cents < 0:
            errors.append("Unit price cannot be negative")
        values["unit_price_cents"] = cents
    except MoneyError as exc:
        errors.append(str(exc))
    return values, errors


def parse_business_form(form: FormData) -> tuple[dict[str, Any], list[str]]:
    errors: list[str] = []
    values: dict[str, Any] = {
        "name": _s(form, "name"),
        "email": _s(form, "email"),
        "phone": _s(form, "phone"),
        "invoice_prefix": _s(form, "invoice_prefix"),
        "default_notes": _s(form, "default_notes"),
    }
    if not values["name"]:
        errors.append("Business name is required")
    if not EMAIL_RE.match(values["email"]):
        errors.append("Enter a valid business email")
    if len(values["invoice_prefix"]) > 20:
        errors.append("Invoice prefix can be at most 20 characters")
    for key, label, minimum in (
        ("next_invoice_number", "Next invoice number", 1),
        ("payment_terms_days", "Payment terms", 0),
    ):
        raw = _s(form, key)
        try:
            number = int(raw)
            if number < minimum:
                raise ValueError
            values[key] = number
        except ValueError:
            errors.append(f"{label} must be a whole number of at least {minimum}")
            values[key] = raw
    values.update(parse_address(form, errors))
    return values, errors


# --- Invoices -----------------------------------------------------------------


def invoice_form_state(invoice: Invoice | None = None, **defaults: Any) -> dict[str, Any]:
    """Values used to render the invoice form, from an existing invoice or defaults."""
    if invoice is None:
        state = {
            "client_id": "",
            "issue_date": date.today().isoformat(),
            "due_date": "",
            "notes": "",
            "discount_kind": "none",
            "discount_value": "",
            "ship_to_enabled": False,
            "ship_to": {k: "" for k in ("name", "line1", "line2", "city", "state", "postal_code")},
            "lines": [dict(BLANK_LINE)],
        }
        state.update(defaults)
        return state

    if invoice.discount_percent is not None:
        kind, value = "percent", format_quantity(invoice.discount_percent)
    elif invoice.discount_amount_cents is not None:
        kind, value = "amount", cents_to_input(invoice.discount_amount_cents)
    else:
        kind, value = "none", ""
    return {
        "client_id": str(invoice.client_id),
        "issue_date": invoice.issue_date.isoformat(),
        "due_date": invoice.due_date.isoformat(),
        "notes": invoice.notes,
        "discount_kind": kind,
        "discount_value": value,
        "ship_to_enabled": invoice.has_ship_to,
        "ship_to": {
            "name": invoice.ship_to_name,
            "line1": invoice.ship_to_line1,
            "line2": invoice.ship_to_line2,
            "city": invoice.ship_to_city,
            "state": invoice.ship_to_state,
            "postal_code": invoice.ship_to_postal_code,
        },
        "lines": [
            {
                "description": line.description,
                "quantity": format_quantity(line.quantity),
                "unit_price": cents_to_input(line.unit_price_cents),
                "item_id": str(line.item_id or ""),
                "amount_cents": line_amount_cents(line.quantity, line.unit_price_cents),
            }
            for line in invoice.lines
        ],
    }


def _raw_lines(form: FormData) -> list[dict[str, str]]:
    rows: dict[int, dict[str, str]] = {}
    for key in form:
        match = LINE_FIELD_RE.match(key)
        if match:
            idx, name = int(match.group(1)), match.group(2)
            rows.setdefault(idx, {})[name] = _s(form, key)
    lines = []
    for idx in sorted(rows):
        row = {
            k: rows[idx].get(k, "") for k in ("description", "quantity", "unit_price", "item_id")
        }
        if any(row[k] for k in ("description", "unit_price", "item_id")):
            row["index"] = str(idx)
            row["amount_cents"] = 0
            lines.append(row)
    return lines


def parse_invoice_form(
    form: FormData, *, lenient: bool = False
) -> tuple[InvoiceDraft, dict[str, Any], list[str]]:
    """Parse the invoice editor form.

    With ``lenient=True`` (used for the live totals preview) incomplete lines are
    skipped instead of reported, so a half-filled form still produces numbers.
    """
    errors: list[str] = []
    ship_enabled = _s(form, "ship_to_enabled") in ("1", "on", "true")
    state: dict[str, Any] = {
        "client_id": _s(form, "client_id"),
        "issue_date": _s(form, "issue_date"),
        "due_date": _s(form, "due_date"),
        "notes": _s(form, "notes"),
        "discount_kind": _s(form, "discount_kind") or "none",
        "discount_value": _s(form, "discount_value"),
        "ship_to_enabled": ship_enabled,
        "ship_to": {
            k: _s(form, f"ship_to_{k}")
            for k in ("name", "line1", "line2", "city", "state", "postal_code")
        },
        "lines": _raw_lines(form),
    }

    client_id = int(state["client_id"]) if state["client_id"].isdigit() else 0
    if not client_id and not lenient:
        errors.append("Choose a client for this invoice")
    issue_date = parse_date(state["issue_date"], "Issue date", errors)
    if issue_date is None:
        if not state["issue_date"] and not lenient:
            errors.append("Issue date is required")
        issue_date = date.today()
    due_date = parse_date(state["due_date"], "Due date", errors)

    discount_percent: Decimal | None = None
    discount_amount: int | None = None
    try:
        if state["discount_kind"] == "percent" and state["discount_value"]:
            discount_percent = parse_decimal(state["discount_value"])
        elif state["discount_kind"] == "amount" and state["discount_value"]:
            discount_amount = parse_amount(state["discount_value"])
    except MoneyError as exc:
        errors.append(f"Discount: {exc}")

    ship_to = ShipTo()
    if ship_enabled:
        ship = state["ship_to"]
        address = {
            "address_line1": ship["line1"],
            "address_line2": ship["line2"],
            "city": ship["city"],
            "state": ship["state"],
            "postal_code": ship["postal_code"],
        }
        if not lenient:
            validate_address(address, errors, required=True)
        ship_to = ShipTo(
            name=ship["name"],
            line1=ship["line1"],
            line2=ship["line2"],
            city=ship["city"],
            state=address["state"].upper(),
            postal_code=ship["postal_code"],
        )

    lines: list[LineDraft] = []
    for idx, row in enumerate(state["lines"], start=1):
        try:
            quantity = parse_decimal(row["quantity"], default=Decimal("1"))
            price = parse_amount(row["unit_price"], allow_blank=lenient) or 0
        except MoneyError as exc:
            if not lenient:
                errors.append(f"Line {idx}: {exc}")
            continue
        item_id = int(row["item_id"]) if row["item_id"].isdigit() else None
        row["amount_cents"] = line_amount_cents(quantity or Decimal("0"), price)
        lines.append(
            LineDraft(
                description=row["description"],
                quantity=quantity or Decimal("0"),
                unit_price_cents=price,
                item_id=item_id,
            )
        )
    if not lines and not lenient:
        errors.append("Add at least one line item")

    if not state["lines"]:
        state["lines"] = [dict(BLANK_LINE)]

    draft = InvoiceDraft(
        client_id=client_id,
        issue_date=issue_date,
        due_date=due_date,
        notes=state["notes"],
        discount_percent=discount_percent,
        discount_amount_cents=discount_amount,
        ship_to=ship_to,
        lines=lines,
    )
    return draft, state, errors
