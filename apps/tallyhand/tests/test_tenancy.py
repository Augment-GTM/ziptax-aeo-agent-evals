"""One business must never see or touch another business's data."""

from tests.support import COPPERLINE, NORTHBEAM, api_headers, make_env


def test_web_user_cannot_open_other_business_invoice():
    env = make_env()
    other = env.first_invoice("Copperline Supply Co.")
    env.login(NORTHBEAM["users"][0][1])
    for path in (
        f"/invoices/{other.id}",
        f"/invoices/{other.id}/print",
        f"/invoices/{other.id}/edit",
    ):
        assert env.client.get(path).status_code == 404, path
    assert env.client.post(f"/invoices/{other.id}/void").status_code == 404


def test_web_user_cannot_open_other_business_client():
    env = make_env()
    other = env.first_client("Copperline Supply Co.")
    env.login(NORTHBEAM["users"][0][1])
    assert env.client.get(f"/clients/{other.id}").status_code == 404
    assert env.client.post(f"/clients/{other.id}/delete").status_code == 404


def test_invoice_list_only_shows_own_invoices():
    env = make_env()
    env.login(COPPERLINE["users"][0][1])
    html = env.client.get("/invoices").text
    assert "CL-0201" in html
    assert "NB-" not in html
    assert "Harbor &amp; Pine Coffee" not in html


def test_api_cannot_read_other_business_records():
    env = make_env()
    other_invoice = env.first_invoice("Copperline Supply Co.")
    other_client = env.first_client("Copperline Supply Co.")
    headers = api_headers(NORTHBEAM)
    assert (
        env.client.get(f"/api/v1/invoices/{other_invoice.id}", headers=headers).status_code == 404
    )
    assert env.client.get(f"/api/v1/clients/{other_client.id}", headers=headers).status_code == 404

    numbers = [
        i["number"] for i in env.client.get("/api/v1/invoices", headers=headers).json()["data"]
    ]
    assert numbers and all(n.startswith("NB-") for n in numbers)


def test_api_cannot_invoice_another_business_client():
    env = make_env()
    other_client = env.first_client("Copperline Supply Co.")
    resp = env.client.post(
        "/api/v1/invoices",
        headers=api_headers(NORTHBEAM),
        json={
            "client_id": other_client.id,
            "lines": [{"description": "Work", "unit_price_cents": 1000}],
        },
    )
    assert resp.status_code == 422


def test_web_form_cannot_invoice_another_business_client():
    env = make_env()
    other_client = env.first_client("Copperline Supply Co.")
    env.login(NORTHBEAM["users"][0][1])
    resp = env.client.post(
        "/invoices/new",
        data={
            "client_id": str(other_client.id),
            "issue_date": "2026-05-01",
            "lines-0-description": "Work",
            "lines-0-quantity": "1",
            "lines-0-unit_price": "10.00",
        },
    )
    assert resp.status_code == 400
    assert "Choose a client" in resp.text
