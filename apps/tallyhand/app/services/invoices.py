"""Invoice lifecycle: create, edit, send, record payment, void.

All functions take the acting Business and only ever touch rows that belong to
it, so callers never need to repeat tenant checks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.models import Business, Client, Invoice, InvoiceLine, InvoiceStatus, Item, Payment
from app.services.numbering import allocate_number
from app.services.totals import TotalsError, discount_cents, invoice_totals, line_amount_cents


class InvoiceError(ValueError):
    pass


@dataclass
class LineDraft:
    description: str
    quantity: Decimal
    unit_price_cents: int
    item_id: int | None = None


@dataclass
class ShipTo:
    name: str = ""
    line1: str = ""
    line2: str = ""
    city: str = ""
    state: str = ""
    postal_code: str = ""


@dataclass
class InvoiceDraft:
    client_id: int
    issue_date: date
    due_date: date | None = None
    notes: str = ""
    discount_percent: Decimal | None = None
    discount_amount_cents: int | None = None
    ship_to: ShipTo = field(default_factory=ShipTo)
    lines: list[LineDraft] = field(default_factory=list)


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def get_invoice(session: Session, business: Business, invoice_id: int) -> Invoice | None:
    return session.scalar(
        select(Invoice)
        .where(Invoice.id == invoice_id, Invoice.business_id == business.id)
        .options(
            selectinload(Invoice.lines),
            selectinload(Invoice.payments),
            selectinload(Invoice.client),
        )
    )


def _validate(session: Session, business: Business, draft: InvoiceDraft) -> Client:
    client = session.scalar(
        select(Client).where(Client.id == draft.client_id, Client.business_id == business.id)
    )
    if client is None:
        raise InvoiceError("Choose a client for this invoice")
    if not draft.lines:
        raise InvoiceError("Add at least one line item")
    item_ids = {line.item_id for line in draft.lines if line.item_id is not None}
    if item_ids:
        owned = set(
            session.scalars(
                select(Item.id).where(Item.id.in_(item_ids), Item.business_id == business.id)
            )
        )
        if owned != item_ids:
            raise InvoiceError("One or more catalog items could not be found")
    for idx, line in enumerate(draft.lines, start=1):
        if not line.description.strip():
            raise InvoiceError(f"Line {idx}: description is required")
        if line.quantity <= 0:
            raise InvoiceError(f"Line {idx}: quantity must be greater than zero")
        if line.unit_price_cents < 0:
            raise InvoiceError(f"Line {idx}: unit price cannot be negative")
    due = draft.due_date
    if due is not None and due < draft.issue_date:
        raise InvoiceError("Due date cannot be before the issue date")
    subtotal = sum(line_amount_cents(ln.quantity, ln.unit_price_cents) for ln in draft.lines)
    try:
        discount_cents(
            subtotal,
            percent=draft.discount_percent,
            amount_cents=draft.discount_amount_cents,
        )
    except TotalsError as exc:
        raise InvoiceError(str(exc)) from exc
    return client


def _apply(invoice: Invoice, business: Business, draft: InvoiceDraft) -> None:
    invoice.client_id = draft.client_id
    invoice.issue_date = draft.issue_date
    invoice.due_date = draft.due_date or (
        draft.issue_date + timedelta(days=business.payment_terms_days)
    )
    invoice.notes = draft.notes.strip()
    invoice.discount_percent = draft.discount_percent
    invoice.discount_amount_cents = draft.discount_amount_cents
    ship = draft.ship_to
    invoice.ship_to_name = ship.name.strip()
    invoice.ship_to_line1 = ship.line1.strip()
    invoice.ship_to_line2 = ship.line2.strip()
    invoice.ship_to_city = ship.city.strip()
    invoice.ship_to_state = ship.state.strip().upper()
    invoice.ship_to_postal_code = ship.postal_code.strip()
    invoice.lines.clear()
    for position, line in enumerate(draft.lines):
        invoice.lines.append(
            InvoiceLine(
                position=position,
                description=line.description.strip(),
                quantity=line.quantity,
                unit_price_cents=line.unit_price_cents,
                item_id=line.item_id,
            )
        )


def create_invoice(session: Session, business: Business, draft: InvoiceDraft) -> Invoice:
    _validate(session, business, draft)
    invoice = Invoice(
        business_id=business.id,
        number=allocate_number(session, business),
        status=InvoiceStatus.DRAFT,
    )
    _apply(invoice, business, draft)
    session.add(invoice)
    session.flush()
    return invoice


def can_edit(invoice: Invoice) -> bool:
    return invoice.is_editable and not invoice.payments


def update_invoice(
    session: Session, business: Business, invoice: Invoice, draft: InvoiceDraft
) -> Invoice:
    if invoice.business_id != business.id:
        raise InvoiceError("Invoice not found")
    if not can_edit(invoice):
        raise InvoiceError("Only unpaid invoices without recorded payments can be edited")
    _validate(session, business, draft)
    _apply(invoice, business, draft)
    if invoice.status == InvoiceStatus.OVERDUE and invoice.due_date >= date.today():
        invoice.status = InvoiceStatus.SENT
    session.flush()
    return invoice


def mark_sent(invoice: Invoice, *, today: date | None = None) -> None:
    if invoice.status != InvoiceStatus.DRAFT:
        raise InvoiceError("Only draft invoices can be marked as sent")
    today = today or date.today()
    invoice.status = InvoiceStatus.OVERDUE if invoice.due_date < today else InvoiceStatus.SENT
    invoice.sent_at = _now()


def record_payment(
    invoice: Invoice,
    *,
    amount_cents: int,
    paid_on: date,
    method: str = "",
    reference: str = "",
) -> Payment:
    if invoice.status not in (InvoiceStatus.SENT, InvoiceStatus.OVERDUE):
        raise InvoiceError("Payments can only be recorded on sent or overdue invoices")
    balance = invoice_totals(invoice).balance_due_cents
    if amount_cents <= 0:
        raise InvoiceError("Payment amount must be greater than zero")
    if amount_cents > balance:
        raise InvoiceError("Payment is larger than the balance due")
    payment = Payment(
        amount_cents=amount_cents,
        paid_on=paid_on,
        method=method.strip(),
        reference=reference.strip(),
    )
    invoice.payments.append(payment)
    if amount_cents == balance:
        invoice.status = InvoiceStatus.PAID
    return payment


def void_invoice(invoice: Invoice) -> None:
    if invoice.status in (InvoiceStatus.PAID, InvoiceStatus.VOID):
        raise InvoiceError("Paid or already-void invoices cannot be voided")
    if invoice.payments:
        raise InvoiceError("Invoices with recorded payments cannot be voided")
    invoice.status = InvoiceStatus.VOID
    invoice.voided_at = _now()


def refresh_overdue(session: Session, business: Business, *, today: date | None = None) -> None:
    """Flip sent invoices past their due date to overdue (and back, if the date moved)."""
    today = today or date.today()
    session.execute(
        update(Invoice)
        .where(
            Invoice.business_id == business.id,
            Invoice.status == InvoiceStatus.SENT,
            Invoice.due_date < today,
        )
        .values(status=InvoiceStatus.OVERDUE)
    )
    session.execute(
        update(Invoice)
        .where(
            Invoice.business_id == business.id,
            Invoice.status == InvoiceStatus.OVERDUE,
            Invoice.due_date >= today,
        )
        .values(status=InvoiceStatus.SENT)
    )
