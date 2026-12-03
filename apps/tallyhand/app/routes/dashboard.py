from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.deps import current_business, current_user
from app.models import Business, Invoice, User
from app.services.invoices import refresh_overdue
from app.services.reporting import dashboard_summary
from app.services.totals import invoice_totals
from app.web import render

router = APIRouter()


@router.get("/")
def home(request: Request):
    target = "/dashboard" if request.session.get("user_id") else "/login"
    return RedirectResponse(target, status_code=303)


@router.get("/dashboard")
def dashboard(
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    refresh_overdue(db, business)
    db.commit()
    summary = dashboard_summary(db, business)
    recent = db.scalars(
        select(Invoice)
        .where(Invoice.business_id == business.id)
        .options(
            selectinload(Invoice.client),
            selectinload(Invoice.lines),
            selectinload(Invoice.payments),
        )
        .order_by(Invoice.issue_date.desc(), Invoice.id.desc())
        .limit(8)
    ).all()
    rows = [(inv, invoice_totals(inv)) for inv in recent]
    return render(
        request,
        "dashboard.html",
        user=user,
        business=business,
        summary=summary,
        rows=rows,
        nav="dashboard",
    )
