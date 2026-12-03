"""Load a realistic starting dataset for local development.

    python -m scripts.seed           # create tables and seed (refuses if data exists)
    python -m scripts.seed --reset   # drop everything first

Dates are relative to today so the dashboard always has current, overdue and
recently paid invoices.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import Base, init_db, make_engine, make_session_factory
from app.models import Business, Client, Item, ItemKind, User
from app.security import api_key_hint, hash_api_key, hash_password
from app.services import invoices as svc
from app.services.totals import invoice_totals

SEED_PASSWORD = "tallyhand123"

BUSINESSES = [
    {
        "key": "northbeam",
        "name": "Northbeam Studio",
        "email": "billing@northbeamstudio.com",
        "phone": "(503) 555-0142",
        "address_line1": "2125 N Williams Ave",
        "address_line2": "Suite 310",
        "city": "Portland",
        "state": "OR",
        "postal_code": "97227",
        "invoice_prefix": "NB-",
        "next_invoice_number": 1041,
        "payment_terms_days": 30,
        "default_notes": "Thank you for your business! ACH: Northbeam Studio LLC, "
        "routing and account details on file with your AP team.",
        "api_key": "th_nb_7Qm4Xc2LpR9vKs8T3wYeA1",
        "users": [
            ("Maya Ortiz", "maya@northbeamstudio.com"),
            ("Sam Whitaker", "sam@northbeamstudio.com"),
        ],
    },
    {
        "key": "copperline",
        "name": "Copperline Supply Co.",
        "email": "accounts@copperlinesupply.com",
        "phone": "(512) 555-0187",
        "address_line1": "4701 E 5th St",
        "address_line2": "",
        "city": "Austin",
        "state": "TX",
        "postal_code": "78702",
        "invoice_prefix": "CL-",
        "next_invoice_number": 201,
        "payment_terms_days": 15,
        "default_notes": "Payment due within 15 days. Make checks payable to Copperline Supply Co.",
        "api_key": "th_cl_Hf6Jd1NzB5gWq0Ua4ErY2",
        "users": [("Luis Bennett", "luis@copperlinesupply.com")],
    },
]

CLIENTS = {
    "northbeam": [
        (
            "Harbor & Pine Coffee",
            "Jenna Park",
            "ap@harborpine.com",
            "(415) 555-0118",
            "1420 Valencia St",
            "",
            "San Francisco",
            "CA",
            "94110",
        ),
        (
            "Lone Star Dental Group",
            "Dr. Ray Alvarez",
            "office@lonestardental.com",
            "(512) 555-0160",
            "3801 N Lamar Blvd",
            "Suite 200",
            "Austin",
            "TX",
            "78756",
        ),
        (
            "Fieldnote Press",
            "Odette Kim",
            "accounts@fieldnotepress.com",
            "(212) 555-0173",
            "245 W 29th St",
            "Floor 7",
            "New York",
            "NY",
            "10001",
        ),
        (
            "Cascadia Outdoor Co.",
            "Ben Hollis",
            "finance@cascadiaoutdoor.com",
            "(206) 555-0129",
            "1100 NW Leary Way",
            "",
            "Seattle",
            "WA",
            "98107",
        ),
        (
            "Wicker Park Yoga",
            "Priya Shah",
            "hello@wickerparkyoga.com",
            "(773) 555-0194",
            "1630 N Milwaukee Ave",
            "2nd Floor",
            "Chicago",
            "IL",
            "60647",
        ),
        (
            "Tidewater Realty",
            "Marcus Bell",
            "marcus@tidewaterrealty.com",
            "(305) 555-0137",
            "501 Brickell Key Dr",
            "Suite 400",
            "Miami",
            "FL",
            "33131",
        ),
        (
            "Summit Peak Ventures",
            "Alana Reyes",
            "ops@summitpeakvc.com",
            "(303) 555-0151",
            "1801 Wewatta St",
            "Suite 900",
            "Denver",
            "CO",
            "80202",
        ),
        (
            "Rose City Bikes",
            "Theo Grant",
            "theo@rosecitybikes.com",
            "(503) 555-0166",
            "2330 SE Division St",
            "",
            "Portland",
            "OR",
            "97202",
        ),
    ],
    "copperline": [
        (
            "Music Row Rehearsal",
            "Dana Coleman",
            "dana@musicrowrehearsal.com",
            "(615) 555-0182",
            "1016 16th Ave S",
            "",
            "Nashville",
            "TN",
            "37212",
        ),
        (
            "Beacon Hill Bistro",
            "Claire Dubois",
            "claire@beaconhillbistro.com",
            "(617) 555-0109",
            "75 Charles St",
            "",
            "Boston",
            "MA",
            "02114",
        ),
        (
            "Ponce Market Hall",
            "Andre Wallace",
            "payables@poncemarkethall.com",
            "(404) 555-0175",
            "675 Ponce De Leon Ave NE",
            "Unit 120",
            "Atlanta",
            "GA",
            "30308",
        ),
        (
            "Saguaro Fitness",
            "Kelly Navarro",
            "kelly@saguarofitness.com",
            "(480) 555-0133",
            "4400 N Scottsdale Rd",
            "Suite 5",
            "Scottsdale",
            "AZ",
            "85251",
        ),
        (
            "Bull City Brewing",
            "Jordan Hayes",
            "jordan@bullcitybrewing.com",
            "(919) 555-0148",
            "120 Morris St",
            "",
            "Durham",
            "NC",
            "27701",
        ),
    ],
}

ITEMS = {
    "northbeam": [
        (
            "identity",
            "Brand identity package",
            "Logo suite, color palette, type system and usage guide",
            ItemKind.SERVICE,
            480000,
            "",
        ),
        (
            "design_hr",
            "Design — hourly",
            "UX/UI and visual design",
            ItemKind.SERVICE,
            14500,
            "hour",
        ),
        (
            "dev_hr",
            "Web development — hourly",
            "Front-end and CMS development",
            ItemKind.SERVICE,
            16500,
            "hour",
        ),
        (
            "care",
            "Website care plan",
            "Monthly updates, backups and uptime monitoring",
            ItemKind.SERVICE,
            35000,
            "month",
        ),
        (
            "photo",
            "Stock photo license",
            "Extended license, single image",
            ItemKind.DIGITAL,
            4900,
            "image",
        ),
        (
            "font",
            "Web font license",
            "Desktop + web license, up to 250k views/mo",
            ItemKind.DIGITAL,
            12000,
            "family",
        ),
    ],
    "copperline": [
        (
            "grinder",
            "Commercial espresso grinder",
            "Burr grinder, 64mm flat burrs",
            ItemKind.PRODUCT,
            124900,
            "each",
        ),
        (
            "pendant",
            "Brass pendant light",
            "Hand-spun brass, 14in shade",
            ItemKind.PRODUCT,
            28950,
            "each",
        ),
        (
            "install_hr",
            "Installation labor",
            "On-site installation, per technician hour",
            ItemKind.SERVICE,
            9500,
            "hour",
        ),
        (
            "plan",
            "Annual equipment maintenance plan",
            "Two scheduled visits plus priority repair",
            ItemKind.SERVICE,
            60000,
            "year",
        ),
        (
            "menu_files",
            "Menu board design files",
            "Print-ready digital files",
            ItemKind.DIGITAL,
            7500,
            "set",
        ),
    ],
}


@dataclass
class InvoiceSpec:
    client: int
    issued_days_ago: int
    status: str  # draft | sent | overdue | paid | partial | void
    lines: list[tuple[str, str] | tuple[str, str, str, int]]  # (item_key, qty) or custom
    paid_after_days: int = 10
    discount_percent: str | None = None
    discount_amount_cents: int | None = None
    ship_to: dict = field(default_factory=dict)
    notes: str | None = None


NORTHBEAM_INVOICES = [
    InvoiceSpec(0, 150, "paid", [("identity", "1")], paid_after_days=21),
    InvoiceSpec(2, 128, "paid", [("design_hr", "18"), ("dev_hr", "32.5")], paid_after_days=27),
    InvoiceSpec(3, 110, "paid", [("care", "3")], paid_after_days=9),
    InvoiceSpec(1, 96, "void", [("design_hr", "6")], notes="Replaced by a revised estimate."),
    InvoiceSpec(
        4,
        88,
        "paid",
        [("design_hr", "12"), ("photo", "8")],
        discount_percent="10",
        paid_after_days=30,
    ),
    InvoiceSpec(5, 74, "overdue", [("dev_hr", "40"), ("font", "2")]),
    InvoiceSpec(
        6,
        61,
        "paid",
        [("identity", "1"), ("design_hr", "10")],
        discount_amount_cents=50000,
        paid_after_days=48,
    ),
    InvoiceSpec(7, 52, "overdue", [("design_hr", "7.25"), ("care", "1")]),
    InvoiceSpec(2, 44, "partial", [("dev_hr", "60"), ("design_hr", "20")]),
    InvoiceSpec(0, 33, "paid", [("care", "1"), ("photo", "3")], paid_after_days=20),
    InvoiceSpec(
        3, 21, "sent", [("dev_hr", "24"), ("custom", "1", "Hosting migration (fixed fee)", 75000)]
    ),
    InvoiceSpec(
        1,
        14,
        "sent",
        [("design_hr", "16"), ("photo", "12")],
        ship_to={
            "name": "Lone Star Dental — Round Rock",
            "line1": "2601 S I-35 Frontage Rd",
            "line2": "Suite 110",
            "city": "Round Rock",
            "state": "TX",
            "postal_code": "78664",
        },
    ),
    InvoiceSpec(6, 9, "paid", [("care", "1")], paid_after_days=4),
    InvoiceSpec(5, 4, "draft", [("dev_hr", "12"), ("font", "1")]),
    InvoiceSpec(
        4,
        1,
        "draft",
        [("custom", "1", "Workshop facilitation — brand sprint", 180000)],
        discount_percent="5",
    ),
]

COPPERLINE_INVOICES = [
    InvoiceSpec(1, 120, "paid", [("grinder", "2"), ("install_hr", "3")], paid_after_days=14),
    InvoiceSpec(
        0,
        95,
        "paid",
        [("pendant", "12"), ("install_hr", "8")],
        paid_after_days=12,
        ship_to={
            "name": "Music Row Rehearsal — Studio B",
            "line1": "1111 17th Ave S",
            "line2": "",
            "city": "Nashville",
            "state": "TN",
            "postal_code": "37212",
        },
    ),
    InvoiceSpec(2, 70, "overdue", [("grinder", "1"), ("plan", "1")]),
    InvoiceSpec(3, 58, "void", [("menu_files", "2")]),
    InvoiceSpec(
        4,
        40,
        "paid",
        [("pendant", "6"), ("install_hr", "4.5"), ("menu_files", "1")],
        discount_amount_cents=10000,
        paid_after_days=13,
    ),
    InvoiceSpec(1, 27, "overdue", [("plan", "1")]),
    InvoiceSpec(
        2,
        18,
        "partial",
        [("grinder", "3"), ("install_hr", "6")],
        ship_to={
            "name": "Ponce Market Hall — Westside kiosk",
            "line1": "1170 Howell Mill Rd NW",
            "line2": "",
            "city": "Atlanta",
            "state": "GA",
            "postal_code": "30318",
        },
    ),
    InvoiceSpec(3, 8, "sent", [("pendant", "4"), ("install_hr", "2")]),
    InvoiceSpec(4, 5, "paid", [("menu_files", "3")], paid_after_days=2),
    InvoiceSpec(
        0,
        2,
        "draft",
        [("grinder", "1"), ("custom", "1", "Freight — LTL delivery", 18500)],
        ship_to={
            "name": "Music Row Rehearsal — Warehouse",
            "line1": "455 Herman St",
            "line2": "",
            "city": "Nashville",
            "state": "TN",
            "postal_code": "37208",
        },
    ),
]

INVOICE_SPECS = {"northbeam": NORTHBEAM_INVOICES, "copperline": COPPERLINE_INVOICES}
METHODS = ["ACH", "Check", "ACH", "Wire", "Card"]


def _build_lines(spec: InvoiceSpec, items: dict[str, Item]) -> list[svc.LineDraft]:
    lines = []
    for entry in spec.lines:
        if entry[0] == "custom":
            _, qty, description, price = entry  # type: ignore[misc]
            lines.append(svc.LineDraft(description, Decimal(qty), price))
        else:
            key, qty = entry[0], entry[1]
            item = items[key]
            lines.append(
                svc.LineDraft(item.name, Decimal(qty), item.unit_price_cents, item_id=item.id)
            )
    return lines


def seed(session: Session, today: date | None = None) -> None:
    today = today or date.today()
    password_hash = hash_password(SEED_PASSWORD)

    for spec in BUSINESSES:
        business = Business(
            name=spec["name"],
            email=spec["email"],
            phone=spec["phone"],
            address_line1=spec["address_line1"],
            address_line2=spec["address_line2"],
            city=spec["city"],
            state=spec["state"],
            postal_code=spec["postal_code"],
            invoice_prefix=spec["invoice_prefix"],
            next_invoice_number=spec["next_invoice_number"],
            payment_terms_days=spec["payment_terms_days"],
            default_notes=spec["default_notes"],
            api_key_hash=hash_api_key(spec["api_key"]),
            api_key_hint=api_key_hint(spec["api_key"]),
        )
        session.add(business)
        session.flush()
        for name, email in spec["users"]:
            session.add(
                User(business_id=business.id, name=name, email=email, password_hash=password_hash)
            )

        clients = []
        for name, contact, email, phone, line1, line2, city, state, zip_code in CLIENTS[
            spec["key"]
        ]:
            client = Client(
                business_id=business.id,
                name=name,
                contact_name=contact,
                email=email,
                phone=phone,
                address_line1=line1,
                address_line2=line2,
                city=city,
                state=state,
                postal_code=zip_code,
            )
            session.add(client)
            clients.append(client)

        items: dict[str, Item] = {}
        for key, name, description, kind, price, unit in ITEMS[spec["key"]]:
            item = Item(
                business_id=business.id,
                name=name,
                description=description,
                kind=kind,
                unit_price_cents=price,
                unit_label=unit,
            )
            session.add(item)
            items[key] = item
        session.flush()

        for idx, inv_spec in enumerate(INVOICE_SPECS[spec["key"]]):
            issue = today - timedelta(days=inv_spec.issued_days_ago)
            draft = svc.InvoiceDraft(
                client_id=clients[inv_spec.client].id,
                issue_date=issue,
                notes=inv_spec.notes if inv_spec.notes is not None else business.default_notes,
                discount_percent=Decimal(inv_spec.discount_percent)
                if inv_spec.discount_percent
                else None,
                discount_amount_cents=inv_spec.discount_amount_cents,
                ship_to=svc.ShipTo(**inv_spec.ship_to),
                lines=_build_lines(inv_spec, items),
            )
            invoice = svc.create_invoice(session, business, draft)
            if inv_spec.status == "draft":
                continue
            if inv_spec.status == "void":
                svc.mark_sent(invoice, today=issue)
                svc.void_invoice(invoice)
                continue
            svc.mark_sent(invoice, today=issue)
            session.flush()
            svc.refresh_overdue(session, business, today=today)
            session.refresh(invoice)
            if inv_spec.status in ("paid", "partial"):
                total = invoice_totals(invoice).total_cents
                amount = total if inv_spec.status == "paid" else total * 2 // 5
                paid_on = min(today, issue + timedelta(days=inv_spec.paid_after_days))
                svc.record_payment(
                    invoice,
                    amount_cents=amount,
                    paid_on=paid_on,
                    method=METHODS[idx % len(METHODS)],
                    reference=f"{1000 + idx * 37}",
                )
        session.flush()
        svc.refresh_overdue(session, business, today=today)
    session.commit()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed the Tallyhand database")
    parser.add_argument("--reset", action="store_true", help="drop all tables before seeding")
    args = parser.parse_args(argv)

    engine = make_engine(get_settings().database_url)
    if args.reset:
        Base.metadata.drop_all(engine)
    init_db(engine)
    session = make_session_factory(engine)()
    try:
        if session.scalar(select(func.count(Business.id))):
            print("Database already has data. Re-run with --reset to start over.")
            return 1
        seed(session)
        print("Seeded 2 businesses. Sign in with:")
        for spec in BUSINESSES:
            for _, email in spec["users"]:
                print(f"  {email} / {SEED_PASSWORD}")
            print(f"  API key for {spec['name']}: {spec['api_key']}")
    finally:
        session.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
