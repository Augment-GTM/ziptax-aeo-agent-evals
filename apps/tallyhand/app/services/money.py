"""Helpers for converting between user-entered amounts and integer cents.

All money in Tallyhand is stored and computed as integer cents. Decimal is used
only at the edges (parsing input, multiplying by fractional quantities).
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("1")


class MoneyError(ValueError):
    pass


def round_cents(value: Decimal) -> int:
    """Round a Decimal number of cents to an int using half-up rounding."""
    return int(value.quantize(CENT, rounding=ROUND_HALF_UP))


def parse_amount(raw: str | None, *, allow_blank: bool = False) -> int | None:
    """Parse a dollar string such as "1,250.50" or "$80" into cents."""
    text = (raw or "").strip().replace(",", "").replace("$", "")
    if not text:
        if allow_blank:
            return None
        raise MoneyError("Amount is required")
    try:
        dollars = Decimal(text)
    except InvalidOperation as exc:
        raise MoneyError(f"'{raw}' is not a valid amount") from exc
    if dollars.as_tuple().exponent < -2:  # type: ignore[operator]
        raise MoneyError("Amounts can have at most two decimal places")
    return round_cents(dollars * 100)


def parse_decimal(raw: str | None, *, default: Decimal | None = None) -> Decimal | None:
    text = (raw or "").strip().replace(",", "")
    if not text:
        return default
    try:
        return Decimal(text)
    except InvalidOperation as exc:
        raise MoneyError(f"'{raw}' is not a valid number") from exc


def cents_to_input(cents: int | None) -> str:
    """Render cents for an <input> value, e.g. 125050 -> "1250.50"."""
    if cents is None:
        return ""
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{cents // 100}.{cents % 100:02d}"


def format_money(cents: int | None, currency: str = "USD") -> str:
    """Render cents for display, e.g. 125050 -> "$1,250.50"."""
    if cents is None:
        return ""
    symbol = "$" if currency == "USD" else f"{currency} "
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{symbol}{cents // 100:,}.{cents % 100:02d}"


def format_quantity(qty: Decimal) -> str:
    if qty == qty.to_integral_value():
        return f"{qty.quantize(Decimal(1)):,}"
    return f"{qty.normalize():f}"
