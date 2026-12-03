from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.deps import current_business, current_user
from app.forms import ADDRESS_FIELDS, parse_client_form
from app.models import Business, Client, Invoice, InvoiceStatus, User
from app.services.totals import invoice_totals
from app.web import flash, render

router = APIRouter(prefix="/clients")

EMPTY_CLIENT = {
    "name": "",
    "contact_name": "",
    "email": "",
    "phone": "",
    **{f: "" for f in ADDRESS_FIELDS},
}


def _get_client(db: Session, business: Business, client_id: int) -> Client:
    client = db.scalar(
        select(Client).where(Client.id == client_id, Client.business_id == business.id)
    )
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")
    return client


@router.get("")
def list_clients(
    request: Request,
    q: str = "",
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    stmt = select(Client).where(Client.business_id == business.id)
    if q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(Client.name.ilike(like), Client.email.ilike(like), Client.city.ilike(like))
        )
    clients = db.scalars(stmt.order_by(Client.name)).all()
    counts = dict(
        db.execute(
            select(Invoice.client_id, func.count(Invoice.id))
            .where(Invoice.business_id == business.id)
            .group_by(Invoice.client_id)
        ).all()
    )
    return render(
        request,
        "clients/list.html",
        user=user,
        business=business,
        clients=clients,
        counts=counts,
        q=q,
        nav="clients",
    )


@router.get("/new")
def new_client(
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
):
    return render(
        request,
        "clients/form.html",
        user=user,
        business=business,
        values=dict(EMPTY_CLIENT),
        errors=[],
        client=None,
        nav="clients",
    )


@router.post("/new")
async def create_client(
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    values, errors = parse_client_form(await request.form())
    if errors:
        return render(
            request,
            "clients/form.html",
            status_code=400,
            user=user,
            business=business,
            values=values,
            errors=errors,
            client=None,
            nav="clients",
        )
    client = Client(business_id=business.id, **values)
    db.add(client)
    db.commit()
    flash(request, f"Client “{client.name}” added.")
    return RedirectResponse(f"/clients/{client.id}", status_code=303)


@router.get("/{client_id}")
def show_client(
    client_id: int,
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    client = _get_client(db, business, client_id)
    invoices = db.scalars(
        select(Invoice)
        .where(Invoice.client_id == client.id, Invoice.business_id == business.id)
        .options(selectinload(Invoice.lines), selectinload(Invoice.payments))
        .order_by(Invoice.issue_date.desc())
    ).all()
    rows = [(inv, invoice_totals(inv)) for inv in invoices]
    open_balance = sum(
        t.balance_due_cents
        for inv, t in rows
        if inv.status in (InvoiceStatus.SENT, InvoiceStatus.OVERDUE)
    )
    return render(
        request,
        "clients/detail.html",
        user=user,
        business=business,
        client=client,
        rows=rows,
        open_balance=open_balance,
        nav="clients",
    )


@router.get("/{client_id}/edit")
def edit_client(
    client_id: int,
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    client = _get_client(db, business, client_id)
    values = {key: getattr(client, key) for key in EMPTY_CLIENT}
    return render(
        request,
        "clients/form.html",
        user=user,
        business=business,
        values=values,
        errors=[],
        client=client,
        nav="clients",
    )


@router.post("/{client_id}/edit")
async def update_client(
    client_id: int,
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    client = _get_client(db, business, client_id)
    values, errors = parse_client_form(await request.form())
    if errors:
        return render(
            request,
            "clients/form.html",
            status_code=400,
            user=user,
            business=business,
            values=values,
            errors=errors,
            client=client,
            nav="clients",
        )
    for key, value in values.items():
        setattr(client, key, value)
    db.commit()
    flash(request, "Client updated.")
    return RedirectResponse(f"/clients/{client.id}", status_code=303)


@router.post("/{client_id}/delete")
def delete_client(
    client_id: int,
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    client = _get_client(db, business, client_id)
    has_invoices = db.scalar(select(func.count(Invoice.id)).where(Invoice.client_id == client.id))
    if has_invoices:
        flash(request, "Clients with invoices can't be deleted.", "error")
        return RedirectResponse(f"/clients/{client.id}", status_code=303)
    db.delete(client)
    db.commit()
    flash(request, "Client deleted.")
    return RedirectResponse("/clients", status_code=303)
