from tests.support import COPPERLINE, NORTHBEAM, api_headers, make_env


def test_missing_api_key_is_rejected():
    env = make_env()
    resp = env.client.get("/api/v1/invoices")
    assert resp.status_code == 401
    assert resp.headers["www-authenticate"] == "Bearer"


def test_invalid_api_key_is_rejected():
    env = make_env()
    resp = env.client.get("/api/v1/clients", headers={"Authorization": "Bearer th_nope"})
    assert resp.status_code == 401


def test_session_cookie_does_not_authenticate_api():
    env = make_env()
    env.login(NORTHBEAM["users"][0][1])
    assert env.client.get("/api/v1/invoices").status_code == 401


def test_x_api_key_header_also_accepted():
    env = make_env()
    resp = env.client.get("/api/v1/clients", headers={"X-API-Key": COPPERLINE["api_key"]})
    assert resp.status_code == 200
    assert resp.json()["count"] == 5


def test_list_invoices_filter_by_status():
    env = make_env()
    resp = env.client.get("/api/v1/invoices?status=draft", headers=api_headers())
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] == 2
    assert {i["status"] for i in body["data"]} == {"draft"}


def test_create_and_fetch_invoice():
    env = make_env()
    client_id = env.client.get("/api/v1/clients", headers=api_headers()).json()["data"][0]["id"]
    resp = env.client.post(
        "/api/v1/invoices",
        headers=api_headers(),
        json={
            "client_id": client_id,
            "issue_date": "2026-04-01",
            "discount_percent": "10",
            "lines": [
                {"description": "Design", "quantity": "2.5", "unit_price_cents": 14500},
                {"description": "Font", "unit_price_cents": 12000},
            ],
        },
    )
    assert resp.status_code == 201, resp.text
    inv = resp.json()
    assert inv["status"] == "draft"
    assert inv["number"].startswith("NB-")
    assert inv["due_date"] == "2026-05-01"
    assert [ln["amount_cents"] for ln in inv["lines"]] == [36250, 12000]
    assert inv["subtotal_cents"] == 48250
    assert inv["discount_cents"] == 4825
    assert inv["total_cents"] == 43425
    assert inv["balance_due_cents"] == 43425

    fetched = env.client.get(f"/api/v1/invoices/{inv['id']}", headers=api_headers()).json()
    assert fetched == inv


def test_catalog_item_fills_description_and_price():
    env = make_env()
    from sqlalchemy import select

    from app.models import Item

    biz = env.business("Northbeam Studio")
    with env.session() as s:
        item = s.scalar(select(Item).where(Item.business_id == biz.id, Item.name.like("Web dev%")))
    client_id = env.client.get("/api/v1/clients", headers=api_headers()).json()["data"][0]["id"]
    resp = env.client.post(
        "/api/v1/invoices",
        headers=api_headers(),
        json={"client_id": client_id, "lines": [{"item_id": item.id, "quantity": "3"}]},
    )
    assert resp.status_code == 201, resp.text
    line = resp.json()["lines"][0]
    assert line["description"] == item.name
    assert line["unit_price_cents"] == item.unit_price_cents
    assert line["amount_cents"] == item.unit_price_cents * 3


def test_send_and_pay_via_api():
    env = make_env()
    client_id = env.client.get("/api/v1/clients", headers=api_headers()).json()["data"][0]["id"]
    inv = env.client.post(
        "/api/v1/invoices",
        headers=api_headers(),
        json={
            "client_id": client_id,
            "lines": [{"description": "Retainer", "unit_price_cents": 50000}],
        },
    ).json()
    sent = env.client.post(f"/api/v1/invoices/{inv['id']}/send", headers=api_headers())
    assert sent.json()["status"] == "sent"
    paid = env.client.post(
        f"/api/v1/invoices/{inv['id']}/payments",
        headers=api_headers(),
        json={"amount_cents": 50000, "method": "ACH"},
    )
    assert paid.status_code == 200
    assert paid.json()["status"] == "paid"
    assert paid.json()["balance_due_cents"] == 0
    again = env.client.post(f"/api/v1/invoices/{inv['id']}/send", headers=api_headers())
    assert again.status_code == 409


def test_create_client_validates_us_address():
    env = make_env()
    bad = env.client.post(
        "/api/v1/clients",
        headers=api_headers(),
        json={
            "name": "Mesa Labs",
            "address": {"line1": "1 Main", "city": "Mesa", "state": "ZZ", "postal_code": "8520"},
        },
    )
    assert bad.status_code == 422

    good = env.client.post(
        "/api/v1/clients",
        headers=api_headers(),
        json={
            "name": "Mesa Labs",
            "email": "ap@mesalabs.com",
            "address": {"line1": "1 Main", "city": "Mesa", "state": "az", "postal_code": "85201"},
        },
    )
    assert good.status_code == 201, good.text
    assert good.json()["address"]["state"] == "AZ"


def test_openapi_lists_v1_routes():
    env = make_env(seeded=False)
    paths = env.client.get("/api/openapi.json").json()["paths"]
    assert "/api/v1/invoices" in paths
    assert "/api/v1/clients" in paths
    assert "/dashboard" not in paths
