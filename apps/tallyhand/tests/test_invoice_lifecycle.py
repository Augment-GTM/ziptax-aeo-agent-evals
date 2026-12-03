from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.models import Business, Client, InvoiceStatus
from app.services import invoices as svc
from app.services.totals import invoice_totals
from tests.support import make_env


def _setup():
    env = make_env(seeded=False)
    s = env.session()
    biz = Business(
        name="Acme Design",
        email="hi@acme.design",
        payment_terms_days=30,
        address_line1="10 Pearl St",
        city="Boulder",
        state="CO",
        postal_code="80302",
    )
    s.add(biz)
    s.flush()
    client = Client(
        business_id=biz.id,
        name="Client Co",
        address_line1="1 Pike St",
        city="Seattle",
        state="WA",
        postal_code="98101",
    )
    s.add(client)
    s.flush()
    return s, biz, client


def _draft(client, issue=date(2026, 1, 10), **kw):
    return svc.InvoiceDraft(
        client_id=client.id,
        issue_date=issue,
        lines=kw.pop("lines", [svc.LineDraft("Design", Decimal("10"), 15000)]),
        **kw,
    )


def test_due_date_defaults_to_payment_terms():
    s, biz, client = _setup()
    inv = svc.create_invoice(s, biz, _draft(client))
    assert inv.status == InvoiceStatus.DRAFT
    assert inv.due_date == date(2026, 2, 9)


def test_send_then_full_payment_marks_paid():
    s, biz, client = _setup()
    inv = svc.create_invoice(s, biz, _draft(client))
    svc.mark_sent(inv, today=date(2026, 1, 10))
    assert inv.status == InvoiceStatus.SENT
    svc.record_payment(inv, amount_cents=150000, paid_on=date(2026, 1, 20))
    assert inv.status == InvoiceStatus.PAID
    assert invoice_totals(inv).balance_due_cents == 0


def test_partial_payment_keeps_invoice_open():
    s, biz, client = _setup()
    inv = svc.create_invoice(s, biz, _draft(client))
    svc.mark_sent(inv, today=date(2026, 1, 10))
    svc.record_payment(inv, amount_cents=50000, paid_on=date(2026, 1, 20))
    assert inv.status == InvoiceStatus.SENT
    assert invoice_totals(inv).balance_due_cents == 100000
    svc.record_payment(inv, amount_cents=100000, paid_on=date(2026, 1, 25))
    assert inv.status == InvoiceStatus.PAID


def test_overpayment_rejected():
    s, biz, client = _setup()
    inv = svc.create_invoice(s, biz, _draft(client))
    svc.mark_sent(inv, today=date(2026, 1, 10))
    with pytest.raises(svc.InvoiceError):
        svc.record_payment(inv, amount_cents=150001, paid_on=date(2026, 1, 20))


def test_cannot_record_payment_on_draft():
    s, biz, client = _setup()
    inv = svc.create_invoice(s, biz, _draft(client))
    with pytest.raises(svc.InvoiceError):
        svc.record_payment(inv, amount_cents=100, paid_on=date(2026, 1, 20))


def test_refresh_overdue_flips_past_due_invoices():
    s, biz, client = _setup()
    inv = svc.create_invoice(s, biz, _draft(client))
    svc.mark_sent(inv, today=date(2026, 1, 10))
    s.flush()
    svc.refresh_overdue(s, biz, today=inv.due_date + timedelta(days=1))
    s.refresh(inv)
    assert inv.status == InvoiceStatus.OVERDUE


def test_void_rules():
    s, biz, client = _setup()
    inv = svc.create_invoice(s, biz, _draft(client))
    svc.void_invoice(inv)
    assert inv.status == InvoiceStatus.VOID
    with pytest.raises(svc.InvoiceError):
        svc.void_invoice(inv)

    paid = svc.create_invoice(s, biz, _draft(client))
    svc.mark_sent(paid, today=date(2026, 1, 10))
    svc.record_payment(paid, amount_cents=1000, paid_on=date(2026, 1, 11))
    with pytest.raises(svc.InvoiceError):
        svc.void_invoice(paid)


def test_edit_blocked_once_payment_recorded():
    s, biz, client = _setup()
    inv = svc.create_invoice(s, biz, _draft(client))
    svc.mark_sent(inv, today=date(2026, 1, 10))
    svc.record_payment(inv, amount_cents=1000, paid_on=date(2026, 1, 11))
    with pytest.raises(svc.InvoiceError):
        svc.update_invoice(s, biz, inv, _draft(client))


def test_validation_errors():
    s, biz, client = _setup()
    with pytest.raises(svc.InvoiceError, match="at least one line"):
        svc.create_invoice(s, biz, _draft(client, lines=[]))
    with pytest.raises(svc.InvoiceError, match="quantity"):
        svc.create_invoice(s, biz, _draft(client, lines=[svc.LineDraft("x", Decimal("0"), 100)]))
    with pytest.raises(svc.InvoiceError, match="Due date"):
        svc.create_invoice(s, biz, _draft(client, due_date=date(2025, 12, 1)))
    with pytest.raises(svc.InvoiceError, match="not both"):
        svc.create_invoice(
            s,
            biz,
            _draft(client, discount_percent=Decimal("5"), discount_amount_cents=100),
        )


def test_ship_to_override_is_stored():
    s, biz, client = _setup()
    inv = svc.create_invoice(
        s,
        biz,
        _draft(
            client,
            ship_to=svc.ShipTo(
                name="Warehouse",
                line1="500 Dock Rd",
                city="Tacoma",
                state="wa",
                postal_code="98421",
            ),
        ),
    )
    assert inv.has_ship_to
    assert inv.ship_to_state == "WA"
    assert inv.ship_to_lines[-1] == "Tacoma, WA 98421"
