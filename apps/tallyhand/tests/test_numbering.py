from datetime import date
from decimal import Decimal

from app.models import Business, Client
from app.services.invoices import InvoiceDraft, LineDraft, create_invoice
from app.services.numbering import format_number, preview_next_number
from tests.support import make_env


def _business(session, name, prefix, start=1):
    biz = Business(
        name=name,
        email=f"{prefix.lower().strip('-')}@example.com",
        invoice_prefix=prefix,
        next_invoice_number=start,
        address_line1="1 Main St",
        city="Boise",
        state="ID",
        postal_code="83702",
    )
    session.add(biz)
    session.flush()
    client = Client(
        business_id=biz.id,
        name=f"{name} client",
        address_line1="2 Main St",
        city="Boise",
        state="ID",
        postal_code="83702",
    )
    session.add(client)
    session.flush()
    return biz, client


def _draft(client):
    return InvoiceDraft(
        client_id=client.id,
        issue_date=date(2026, 3, 1),
        lines=[LineDraft("Consulting", Decimal("1"), 10000)],
    )


def test_format_number_pads():
    assert format_number("INV-", 7) == "INV-0007"
    assert format_number("", 12345) == "12345"


def test_numbers_are_sequential_per_business():
    env = make_env(seeded=False)
    with env.session() as s:
        a, a_client = _business(s, "Alpha", "A-")
        b, b_client = _business(s, "Bravo", "B-", start=500)
        numbers_a = [create_invoice(s, a, _draft(a_client)).number for _ in range(3)]
        numbers_b = [create_invoice(s, b, _draft(b_client)).number for _ in range(2)]
        s.commit()
        assert numbers_a == ["A-0001", "A-0002", "A-0003"]
        assert numbers_b == ["B-0500", "B-0501"]
        assert a.next_invoice_number == 4
        assert preview_next_number(b) == "B-0502"


def test_sequence_skips_numbers_already_used():
    env = make_env(seeded=False)
    with env.session() as s:
        biz, client = _business(s, "Alpha", "A-")
        create_invoice(s, biz, _draft(client))  # A-0001
        create_invoice(s, biz, _draft(client))  # A-0002
        biz.next_invoice_number = 1  # moved backwards in settings
        assert create_invoice(s, biz, _draft(client)).number == "A-0003"


def test_seeded_numbers_follow_business_settings():
    env = make_env()
    inv = env.first_invoice("Northbeam Studio")
    assert inv.number == "NB-1041"
