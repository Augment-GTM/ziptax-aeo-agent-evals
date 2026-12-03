"""Per-business invoice numbering: <prefix><zero-padded sequence>, e.g. INV-0042."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Business, Invoice

PAD_WIDTH = 4


def format_number(prefix: str, sequence: int) -> str:
    return f"{prefix}{sequence:0{PAD_WIDTH}d}"


def preview_next_number(business: Business) -> str:
    return format_number(business.invoice_prefix, business.next_invoice_number)


def allocate_number(session: Session, business: Business) -> str:
    """Reserve the next free invoice number for a business and advance its sequence.

    If the sequence was moved backwards in settings and the candidate number is
    already taken, keep advancing until a free number is found.
    """
    existing = set(
        session.scalars(select(Invoice.number).where(Invoice.business_id == business.id))
    )
    sequence = max(1, business.next_invoice_number)
    candidate = format_number(business.invoice_prefix, sequence)
    while candidate in existing:
        sequence += 1
        candidate = format_number(business.invoice_prefix, sequence)
    business.next_invoice_number = sequence + 1
    return candidate
