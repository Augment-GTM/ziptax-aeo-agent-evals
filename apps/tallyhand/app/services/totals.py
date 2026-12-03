"""Invoice totals.

This is the single place where invoice amounts are calculated. The web UI,
the JSON API and the printable invoice all call into this module, so any
change to how an invoice adds up belongs here.

Rules:
  * Each line amount is quantity x unit price, rounded half-up to the cent.
  * Subtotal is the sum of the rounded line amounts.
  * An optional discount is applied to the subtotal, either as a percentage
    (rounded half-up to the cent) or as a fixed amount. A discount never
    exceeds the subtotal.
  * Total = subtotal - discount.
  * Balance due = total - payments recorded (never below zero).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Protocol

from app.services.money import round_cents


class LineLike(Protocol):
    quantity: Decimal
    unit_price_cents: int


@dataclass(frozen=True)
class LineInput:
    quantity: Decimal
    unit_price_cents: int


@dataclass(frozen=True)
class InvoiceTotals:
    line_amounts: list[int] = field(default_factory=list)
    subtotal_cents: int = 0
    discount_cents: int = 0
    total_cents: int = 0
    amount_paid_cents: int = 0
    balance_due_cents: int = 0

    @property
    def has_discount(self) -> bool:
        return self.discount_cents > 0


class TotalsError(ValueError):
    pass


def line_amount_cents(quantity: Decimal, unit_price_cents: int) -> int:
    return round_cents(Decimal(quantity) * Decimal(unit_price_cents))


def discount_cents(
    subtotal_cents: int,
    *,
    percent: Decimal | None = None,
    amount_cents: int | None = None,
) -> int:
    if percent is not None and amount_cents is not None:
        raise TotalsError("Use either a percentage or a fixed discount, not both")
    if percent is not None:
        if percent < 0 or percent > 100:
            raise TotalsError("Discount percentage must be between 0 and 100")
        value = round_cents(Decimal(subtotal_cents) * Decimal(percent) / Decimal(100))
    elif amount_cents is not None:
        if amount_cents < 0:
            raise TotalsError("Discount amount cannot be negative")
        value = amount_cents
    else:
        return 0
    return max(0, min(value, subtotal_cents))


def compute_totals(
    lines: Sequence[LineLike],
    *,
    discount_percent: Decimal | None = None,
    discount_amount_cents: int | None = None,
    payments_cents: Iterable[int] = (),
) -> InvoiceTotals:
    amounts = [line_amount_cents(line.quantity, line.unit_price_cents) for line in lines]
    subtotal = sum(amounts)
    discount = discount_cents(
        subtotal, percent=discount_percent, amount_cents=discount_amount_cents
    )
    total = subtotal - discount
    paid = sum(payments_cents)
    return InvoiceTotals(
        line_amounts=amounts,
        subtotal_cents=subtotal,
        discount_cents=discount,
        total_cents=total,
        amount_paid_cents=paid,
        balance_due_cents=max(0, total - paid),
    )


def invoice_totals(invoice) -> InvoiceTotals:
    """Totals for a persisted Invoice model instance."""
    return compute_totals(
        invoice.lines,
        discount_percent=invoice.discount_percent,
        discount_amount_cents=invoice.discount_amount_cents,
        payments_cents=[p.amount_cents for p in invoice.payments],
    )
