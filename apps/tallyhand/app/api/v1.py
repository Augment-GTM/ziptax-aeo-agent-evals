"""Public JSON API, v1. Authenticated with a per-business API key."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.schemas import (
    ClientCreate,
    ClientList,
    ClientOut,
    InvoiceCreate,
    InvoiceList,
    InvoiceOut,
    InvoiceSummaryOut,
    LineOut,
    PaymentCreate,
    PaymentOut,
    ShipToAddress,
)
from app.db import get_db
from app.deps import api_business
from app.models import Business, Client, Invoice, InvoiceStatus, Item
from app.services import invoices as svc
from app.services.totals import invoice_totals

router = APIRouter(prefix="/api/v1", tags=["v1"])


# --- serializers ----------------------------------------------------------------


def invoice_out(invoice: Invoice, business: Business) -> InvoiceOut:
    totals = invoice_totals(invoice)
    ship_to = None
    if invoice.has_ship_to:
        ship_to = ShipToAddress(
            name=invoice.ship_to_name,
            line1=invoice.ship_to_line1,
            line2=invoice.ship_to_line2,
            city=invoice.ship_to_city,
            state=invoice.ship_to_state,
            postal_code=invoice.ship_to_postal_code,
        )
    return InvoiceOut(
        id=invoice.id,
        number=invoice.number,
        status=invoice.status,
        client_id=invoice.client_id,
        client_name=invoice.client.name,
        currency=business.currency,
        issue_date=invoice.issue_date,
        due_date=invoice.due_date,
        notes=invoice.notes,
        ship_to=ship_to,
        lines=[
            LineOut(
                description=line.description,
                quantity=line.quantity,
                unit_price_cents=line.unit_price_cents,
                amount_cents=amount,
                item_id=line.item_id,
            )
            for line, amount in zip(invoice.lines, totals.line_amounts, strict=True)
        ],
        discount_percent=invoice.discount_percent,
        discount_amount_cents=invoice.discount_amount_cents,
        subtotal_cents=totals.subtotal_cents,
        discount_cents=totals.discount_cents,
        total_cents=totals.total_cents,
        amount_paid_cents=totals.amount_paid_cents,
        balance_due_cents=totals.balance_due_cents,
        payments=[PaymentOut.model_validate(p) for p in invoice.payments],
    )


def _get_invoice(db: Session, business: Business, invoice_id: int) -> Invoice:
    invoice = svc.get_invoice(db, business, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return invoice


# --- clients --------------------------------------------------------------------


@router.get("/clients", response_model=ClientList)
def list_clients(
    business: Business = Depends(api_business),
    db: Session = Depends(get_db),
):
    clients = db.scalars(
        select(Client).where(Client.business_id == business.id).order_by(Client.name)
    ).all()
    data = [ClientOut.from_model(c) for c in clients]
    return ClientList(data=data, count=len(data))


@router.post("/clients", response_model=ClientOut, status_code=status.HTTP_201_CREATED)
def create_client(
    payload: ClientCreate,
    business: Business = Depends(api_business),
    db: Session = Depends(get_db),
):
    addr = payload.address
    client = Client(
        business_id=business.id,
        name=payload.name,
        contact_name=payload.contact_name,
        email=payload.email,
        phone=payload.phone,
        address_line1=addr.line1,
        address_line2=addr.line2,
        city=addr.city,
        state=addr.state,
        postal_code=addr.postal_code,
        country=addr.country,
    )
    db.add(client)
    db.commit()
    db.refresh(client)
    return ClientOut.from_model(client)


@router.get("/clients/{client_id}", response_model=ClientOut)
def get_client(
    client_id: int,
    business: Business = Depends(api_business),
    db: Session = Depends(get_db),
):
    client = db.scalar(
        select(Client).where(Client.id == client_id, Client.business_id == business.id)
    )
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")
    return ClientOut.from_model(client)


# --- invoices -------------------------------------------------------------------


@router.get("/invoices", response_model=InvoiceList)
def list_invoices(
    status_filter: InvoiceStatus | None = Query(default=None, alias="status"),
    client_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    business: Business = Depends(api_business),
    db: Session = Depends(get_db),
):
    svc.refresh_overdue(db, business)
    db.commit()
    stmt = (
        select(Invoice)
        .where(Invoice.business_id == business.id)
        .options(
            selectinload(Invoice.client),
            selectinload(Invoice.lines),
            selectinload(Invoice.payments),
        )
        .order_by(Invoice.issue_date.desc(), Invoice.id.desc())
    )
    if status_filter is not None:
        stmt = stmt.where(Invoice.status == status_filter)
    if client_id is not None:
        stmt = stmt.where(Invoice.client_id == client_id)
    invoices = db.scalars(stmt.limit(limit).offset(offset)).all()
    data = []
    for inv in invoices:
        totals = invoice_totals(inv)
        data.append(
            InvoiceSummaryOut(
                id=inv.id,
                number=inv.number,
                status=inv.status,
                client_id=inv.client_id,
                client_name=inv.client.name,
                issue_date=inv.issue_date,
                due_date=inv.due_date,
                total_cents=totals.total_cents,
                balance_due_cents=totals.balance_due_cents,
            )
        )
    return InvoiceList(data=data, count=len(data))


@router.post("/invoices", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
def create_invoice(
    payload: InvoiceCreate,
    business: Business = Depends(api_business),
    db: Session = Depends(get_db),
):
    item_ids = {line.item_id for line in payload.lines if line.item_id is not None}
    catalog = {
        item.id: item
        for item in db.scalars(
            select(Item).where(Item.id.in_(item_ids), Item.business_id == business.id)
        )
    }
    lines = []
    for idx, line in enumerate(payload.lines, start=1):
        item = catalog.get(line.item_id) if line.item_id is not None else None
        if line.item_id is not None and item is None:
            raise HTTPException(status_code=422, detail=f"Line {idx}: item not found")
        description = line.description or (item.name if item else "")
        price = line.unit_price_cents
        if price is None:
            if item is None:
                raise HTTPException(
                    status_code=422, detail=f"Line {idx}: unit_price_cents is required"
                )
            price = item.unit_price_cents
        lines.append(
            svc.LineDraft(
                description=description,
                quantity=line.quantity,
                unit_price_cents=price,
                item_id=line.item_id,
            )
        )
    ship = payload.ship_to
    draft = svc.InvoiceDraft(
        client_id=payload.client_id,
        issue_date=payload.issue_date or date.today(),
        due_date=payload.due_date,
        notes=payload.notes,
        discount_percent=payload.discount_percent,
        discount_amount_cents=payload.discount_amount_cents,
        ship_to=svc.ShipTo(
            name=ship.name,
            line1=ship.line1,
            line2=ship.line2,
            city=ship.city,
            state=ship.state,
            postal_code=ship.postal_code,
        )
        if ship
        else svc.ShipTo(),
        lines=lines,
    )
    try:
        invoice = svc.create_invoice(db, business, draft)
        db.commit()
    except svc.InvoiceError as exc:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return invoice_out(_get_invoice(db, business, invoice.id), business)


@router.get("/invoices/{invoice_id}", response_model=InvoiceOut)
def get_invoice(
    invoice_id: int,
    business: Business = Depends(api_business),
    db: Session = Depends(get_db),
):
    return invoice_out(_get_invoice(db, business, invoice_id), business)


@router.post("/invoices/{invoice_id}/send", response_model=InvoiceOut)
def send_invoice(
    invoice_id: int,
    business: Business = Depends(api_business),
    db: Session = Depends(get_db),
):
    invoice = _get_invoice(db, business, invoice_id)
    try:
        svc.mark_sent(invoice)
        db.commit()
    except svc.InvoiceError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return invoice_out(invoice, business)


@router.post("/invoices/{invoice_id}/payments", response_model=InvoiceOut)
def record_payment(
    invoice_id: int,
    payload: PaymentCreate,
    business: Business = Depends(api_business),
    db: Session = Depends(get_db),
):
    invoice = _get_invoice(db, business, invoice_id)
    try:
        svc.record_payment(
            invoice,
            amount_cents=payload.amount_cents,
            paid_on=payload.paid_on or date.today(),
            method=payload.method,
            reference=payload.reference,
        )
        db.commit()
    except svc.InvoiceError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return invoice_out(invoice, business)
