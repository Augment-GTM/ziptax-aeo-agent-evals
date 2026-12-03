"""Dashboard figures."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import Business, Invoice, InvoiceStatus, Payment
from app.services.totals import invoice_totals


@dataclass(frozen=True)
class DashboardSummary:
    outstanding_cents: int
    outstanding_count: int
    overdue_cents: int
    overdue_count: int
    paid_this_month_cents: int
    draft_count: int


def dashboard_summary(
    session: Session, business: Business, *, today: date | None = None
) -> DashboardSummary:
    today = today or date.today()
    open_invoices = session.scalars(
        select(Invoice)
        .where(
            Invoice.business_id == business.id,
            Invoice.status.in_([InvoiceStatus.SENT, InvoiceStatus.OVERDUE]),
        )
        .options(selectinload(Invoice.lines), selectinload(Invoice.payments))
    ).all()

    outstanding = overdue = overdue_count = 0
    for inv in open_invoices:
        balance = invoice_totals(inv).balance_due_cents
        outstanding += balance
        if inv.status == InvoiceStatus.OVERDUE:
            overdue += balance
            overdue_count += 1

    month_start = today.replace(day=1)
    paid_this_month = session.scalar(
        select(func.coalesce(func.sum(Payment.amount_cents), 0))
        .join(Invoice, Payment.invoice_id == Invoice.id)
        .where(
            Invoice.business_id == business.id,
            Payment.paid_on >= month_start,
            Payment.paid_on <= today,
        )
    )
    draft_count = session.scalar(
        select(func.count(Invoice.id)).where(
            Invoice.business_id == business.id, Invoice.status == InvoiceStatus.DRAFT
        )
    )
    return DashboardSummary(
        outstanding_cents=outstanding,
        outstanding_count=len(open_invoices),
        overdue_cents=overdue,
        overdue_count=overdue_count,
        paid_this_month_cents=int(paid_this_month or 0),
        draft_count=int(draft_count or 0),
    )
