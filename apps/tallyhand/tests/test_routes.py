import re

from sqlalchemy import select

from app.models import Invoice, InvoiceStatus
from tests.support import NORTHBEAM, make_env

MAYA = NORTHBEAM["users"][0][1]


def test_pages_require_login():
    env = make_env(seeded=False)
    resp = env.client.get("/invoices", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/login?next=/invoices"


def test_bad_password_shows_error():
    env = make_env()
    resp = env.login(MAYA, "wrong")
    assert resp.status_code == 400
    assert "didn" in resp.text


def test_login_and_core_pages_render():
    env = make_env()
    resp = env.login(MAYA)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/dashboard"

    dash = env.client.get("/dashboard")
    assert dash.status_code == 200
    assert "Outstanding" in dash.text and "Paid this month" in dash.text
    for path in ("/invoices", "/clients", "/items", "/settings", "/invoices/new", "/clients/new"):
        assert env.client.get(path).status_code == 200, path

    inv = env.first_invoice("Northbeam Studio")
    detail = env.client.get(f"/invoices/{inv.id}")
    assert detail.status_code == 200 and inv.number in detail.text
    printable = env.client.get(f"/invoices/{inv.id}/print")
    assert printable.status_code == 200 and "print.css" in printable.text


def test_logout_clears_session():
    env = make_env()
    env.login(MAYA)
    env.client.post("/logout")
    assert env.client.get("/dashboard", follow_redirects=False).status_code == 303


def test_create_invoice_through_form_and_mark_sent():
    env = make_env()
    env.login(MAYA)
    client = env.first_client("Northbeam Studio")
    resp = env.client.post(
        "/invoices/new",
        data={
            "client_id": str(client.id),
            "issue_date": "2026-06-01",
            "due_date": "2026-06-15",
            "discount_kind": "amount",
            "discount_value": "25",
            "lines-0-description": "Design review",
            "lines-0-quantity": "1.5",
            "lines-0-unit_price": "145.00",
            "lines-3-description": "Stock photo",
            "lines-3-quantity": "2",
            "lines-3-unit_price": "49",
            "lines-7-description": "",
            "lines-7-quantity": "1",
            "lines-7-unit_price": "",
            "ship_to_enabled": "1",
            "ship_to_line1": "88 Pier Ave",
            "ship_to_city": "Santa Monica",
            "ship_to_state": "CA",
            "ship_to_postal_code": "90405",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text
    invoice_id = int(re.search(r"/invoices/(\d+)", resp.headers["location"]).group(1))

    page = env.client.get(f"/invoices/{invoice_id}").text
    assert "$217.50" in page  # 1.5 x 145
    assert "$315.50" in page  # subtotal
    assert "$290.50" in page  # total after $25 off
    assert "Santa Monica, CA 90405" in page

    env.client.post(f"/invoices/{invoice_id}/send")
    env.client.post(
        f"/invoices/{invoice_id}/payments",
        data={"amount": "290.50", "paid_on": "2026-06-10", "method": "Check"},
    )
    with env.session() as s:
        inv = s.scalar(select(Invoice).where(Invoice.id == invoice_id))
        assert inv.status == InvoiceStatus.PAID
        assert len(inv.lines) == 2


def test_invoice_form_errors_rerender_with_input():
    env = make_env()
    env.login(MAYA)
    resp = env.client.post(
        "/invoices/new",
        data={"client_id": "", "issue_date": "2026-06-01", "lines-0-description": "Kept text"},
    )
    assert resp.status_code == 400
    assert "Choose a client" in resp.text
    assert "Kept text" in resp.text


def test_totals_preview_uses_server_math():
    env = make_env()
    env.login(MAYA)
    resp = env.client.post(
        "/invoices/preview",
        data={
            "discount_kind": "percent",
            "discount_value": "10",
            "lines-0-description": "A",
            "lines-0-quantity": "1",
            "lines-0-unit_price": "123.45",
            "lines-2-description": "B",
            "lines-2-quantity": "abc",
        },
    )
    assert resp.status_code == 200
    assert "$123.45" in resp.text
    assert "$12.35" in resp.text
    assert "$111.10" in resp.text
    assert '"0": "$123.45"' in resp.text


def test_client_crud():
    env = make_env()
    env.login(MAYA)
    bad = env.client.post("/clients/new", data={"name": "Gulf Coast Kayak", "state": "XX"})
    assert bad.status_code == 400
    assert "ZIP code" in bad.text

    resp = env.client.post(
        "/clients/new",
        data={
            "name": "Gulf Coast Kayak",
            "email": "hi@gulfcoastkayak.com",
            "address_line1": "300 Water St",
            "city": "Corpus Christi",
            "state": "TX",
            "postal_code": "78401",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303
    location = resp.headers["location"]
    assert "Gulf Coast Kayak" in env.client.get(location).text
    env.client.post(f"{location}/delete")
    assert env.client.get(location).status_code == 404


def test_settings_update_and_api_key_rotation():
    env = make_env()
    env.login(MAYA)
    form = {
        "name": "Northbeam Studio LLC",
        "email": "billing@northbeamstudio.com",
        "invoice_prefix": "NBS-",
        "next_invoice_number": "2000",
        "payment_terms_days": "45",
        "address_line1": "2125 N Williams Ave",
        "city": "Portland",
        "state": "OR",
        "postal_code": "97227",
    }
    assert env.client.post("/settings", data=form, follow_redirects=False).status_code == 303
    assert "NBS-2000" in env.client.get("/settings").text

    old_key = NORTHBEAM["api_key"]
    page = env.client.post("/settings/api-key").text
    new_key = re.search(r"(th_[A-Za-z0-9_\-]{20,})", page).group(1)
    assert new_key != old_key
    auth = {"Authorization": f"Bearer {old_key}"}
    assert env.client.get("/api/v1/clients", headers=auth).status_code == 401
    auth = {"Authorization": f"Bearer {new_key}"}
    assert env.client.get("/api/v1/clients", headers=auth).status_code == 200
