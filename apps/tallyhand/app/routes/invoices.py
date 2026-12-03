from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.deps import current_business, current_user
from app.forms import invoice_form_state, parse_invoice_form
from app.models import Business, Client, Invoice, InvoiceStatus, Item, User
from app.services import invoices as svc
from app.services.money import MoneyError, cents_to_input, format_money, parse_amount
from app.services.numbering import preview_next_number
from app.services.totals import InvoiceTotals, TotalsError, compute_totals, invoice_totals
from app.web import flash, render

router = APIRouter(prefix="/invoices")

STATUS_FILTERS = ["all", *[s.value for s in InvoiceStatus]]


def _load(db: Session, business: Business, invoice_id: int) -> Invoice:
    invoice = svc.get_invoice(db, business, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return invoice


def _editor_context(db: Session, business: Business) -> dict:
    clients = db.scalars(
        select(Client).where(Client.business_id == business.id).order_by(Client.name)
    ).all()
    items = db.scalars(
        select(Item)
        .where(Item.business_id == business.id, Item.archived.is_(False))
        .order_by(Item.name)
    ).all()
    return {"clients": clients, "items": items}


def draft_totals(draft: svc.InvoiceDraft) -> InvoiceTotals:
    """Totals for an unsaved draft; an invalid discount is ignored for display."""
    try:
        return compute_totals(
            draft.lines,
            discount_percent=draft.discount_percent,
            discount_amount_cents=draft.discount_amount_cents,
        )
    except TotalsError:
        return compute_totals(draft.lines)


def _render_editor(request, db, user, business, *, form, totals, errors, invoice, status_code=200):
    return render(
        request,
        "invoices/form.html",
        status_code=status_code,
        user=user,
        business=business,
        form=form,
        errors=errors,
        invoice=invoice,
        totals=totals,
        next_number=preview_next_number(business),
        nav="invoices",
        **_editor_context(db, business),
    )


@router.get("")
def list_invoices(
    request: Request,
    status: str = "all",
    q: str = "",
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    svc.refresh_overdue(db, business)
    db.commit()
    stmt = (
        select(Invoice)
        .join(Client, Invoice.client_id == Client.id)
        .where(Invoice.business_id == business.id)
        .options(
            selectinload(Invoice.client),
            selectinload(Invoice.lines),
            selectinload(Invoice.payments),
        )
    )
    if status in STATUS_FILTERS and status != "all":
        stmt = stmt.where(Invoice.status == InvoiceStatus(status))
    if q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Invoice.number.ilike(like), Client.name.ilike(like)))
    invoices = db.scalars(stmt.order_by(Invoice.issue_date.desc(), Invoice.id.desc())).all()
    rows = [(inv, invoice_totals(inv)) for inv in invoices]
    return render(
        request,
        "invoices/list.html",
        user=user,
        business=business,
        rows=rows,
        status=status,
        statuses=STATUS_FILTERS,
        q=q,
        nav="invoices",
    )


@router.get("/new")
def new_invoice(
    request: Request,
    client_id: int | None = None,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    form = invoice_form_state(
        client_id=str(client_id or ""),
        notes=business.default_notes,
    )
    return _render_editor(
        request, db, user, business, form=form, totals=compute_totals([]), errors=[], invoice=None
    )


@router.post("/new")
async def create_invoice(
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    draft, form, errors = parse_invoice_form(await request.form())
    if not errors:
        try:
            invoice = svc.create_invoice(db, business, draft)
            db.commit()
        except svc.InvoiceError as exc:
            db.rollback()
            errors = [str(exc)]
    if errors:
        return _render_editor(
            request,
            db,
            user,
            business,
            form=form,
            totals=draft_totals(draft),
            errors=errors,
            invoice=None,
            status_code=400,
        )
    flash(request, f"Invoice {invoice.number} created as a draft.")
    return RedirectResponse(f"/invoices/{invoice.id}", status_code=303)


@router.post("/preview")
async def preview_totals(
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
):
    """Live totals for the editor. Uses the same totals module as everything else."""
    draft, form, _ = parse_invoice_form(await request.form(), lenient=True)
    return render(
        request,
        "invoices/_totals.html",
        totals=draft_totals(draft),
        line_amounts={
            row["index"]: format_money(row["amount_cents"], business.currency)
            for row in form["lines"]
            if "index" in row
        },
        business=business,
        flashes=[],
    )


@router.get("/{invoice_id}")
def show_invoice(
    invoice_id: int,
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    invoice = _load(db, business, invoice_id)
    totals = invoice_totals(invoice)
    return render(
        request,
        "invoices/detail.html",
        user=user,
        business=business,
        invoice=invoice,
        totals=totals,
        can_edit=svc.can_edit(invoice),
        payment_default=cents_to_input(totals.balance_due_cents),
        nav="invoices",
    )


@router.get("/{invoice_id}/print")
def print_invoice(
    invoice_id: int,
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    invoice = _load(db, business, invoice_id)
    return render(
        request,
        "invoices/print.html",
        business=business,
        invoice=invoice,
        totals=invoice_totals(invoice),
    )


@router.get("/{invoice_id}/edit")
def edit_invoice(
    invoice_id: int,
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    invoice = _load(db, business, invoice_id)
    if not svc.can_edit(invoice):
        flash(request, "This invoice can no longer be edited.", "error")
        return RedirectResponse(f"/invoices/{invoice.id}", status_code=303)
    return _render_editor(
        request,
        db,
        user,
        business,
        form=invoice_form_state(invoice),
        totals=invoice_totals(invoice),
        errors=[],
        invoice=invoice,
    )


@router.post("/{invoice_id}/edit")
async def update_invoice(
    invoice_id: int,
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    invoice = _load(db, business, invoice_id)
    draft, form, errors = parse_invoice_form(await request.form())
    if not errors:
        try:
            svc.update_invoice(db, business, invoice, draft)
            db.commit()
        except svc.InvoiceError as exc:
            db.rollback()
            errors = [str(exc)]
            invoice = _load(db, business, invoice_id)
    if errors:
        return _render_editor(
            request,
            db,
            user,
            business,
            form=form,
            totals=draft_totals(draft),
            errors=errors,
            invoice=invoice,
            status_code=400,
        )
    flash(request, f"Invoice {invoice.number} saved.")
    return RedirectResponse(f"/invoices/{invoice.id}", status_code=303)


def _action(request: Request, db: Session, invoice: Invoice, fn, message: str):
    try:
        fn()
        db.commit()
        flash(request, message)
    except svc.InvoiceError as exc:
        db.rollback()
        flash(request, str(exc), "error")
    return RedirectResponse(f"/invoices/{invoice.id}", status_code=303)


@router.post("/{invoice_id}/send")
def send_invoice(
    invoice_id: int,
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    invoice = _load(db, business, invoice_id)
    return _action(
        request, db, invoice, lambda: svc.mark_sent(invoice), f"{invoice.number} marked as sent."
    )


@router.post("/{invoice_id}/payments")
def add_payment(
    invoice_id: int,
    request: Request,
    amount: str = Form(""),
    paid_on: str = Form(""),
    method: str = Form(""),
    reference: str = Form(""),
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    invoice = _load(db, business, invoice_id)

    def _record():
        try:
            cents = parse_amount(amount)
        except MoneyError as exc:
            raise svc.InvoiceError(str(exc)) from exc
        try:
            when = date.fromisoformat(paid_on) if paid_on else date.today()
        except ValueError as exc:
            raise svc.InvoiceError("Payment date is not valid") from exc
        svc.record_payment(
            invoice, amount_cents=cents or 0, paid_on=when, method=method, reference=reference
        )

    return _action(request, db, invoice, _record, "Payment recorded.")


@router.post("/{invoice_id}/void")
def void_invoice(
    invoice_id: int,
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    invoice = _load(db, business, invoice_id)
    return _action(
        request, db, invoice, lambda: svc.void_invoice(invoice), f"{invoice.number} voided."
    )


@router.post("/{invoice_id}/delete")
def delete_invoice(
    invoice_id: int,
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    invoice = _load(db, business, invoice_id)
    if invoice.status != InvoiceStatus.DRAFT:
        flash(request, "Only drafts can be deleted. Void the invoice instead.", "error")
        return RedirectResponse(f"/invoices/{invoice.id}", status_code=303)
    number = invoice.number
    db.delete(invoice)
    db.commit()
    flash(request, f"Draft {number} deleted.")
    return RedirectResponse("/invoices", status_code=303)
