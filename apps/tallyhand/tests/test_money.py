from decimal import Decimal

import pytest

from app.services.money import (
    MoneyError,
    cents_to_input,
    format_money,
    format_quantity,
    parse_amount,
)


@pytest.mark.parametrize(
    ("raw", "cents"),
    [
        ("80", 8000),
        ("$1,250.50", 125050),
        (" 0.07 ", 7),
        ("19.9", 1990),
        ("0", 0),
    ],
)
def test_parse_amount(raw, cents):
    assert parse_amount(raw) == cents


@pytest.mark.parametrize("raw", ["abc", "1.234", "", "12..5"])
def test_parse_amount_rejects_bad_input(raw):
    with pytest.raises(MoneyError):
        parse_amount(raw)


def test_parse_amount_blank_allowed():
    assert parse_amount("  ", allow_blank=True) is None


def test_formatting():
    assert format_money(125050) == "$1,250.50"
    assert format_money(5) == "$0.05"
    assert format_money(-1999) == "-$19.99"
    assert cents_to_input(125050) == "1250.50"
    assert cents_to_input(None) == ""
    assert format_quantity(Decimal("2.500")) == "2.5"
    assert format_quantity(Decimal("3.000")) == "3"
    assert format_quantity(Decimal("10")) == "10"
    assert format_quantity(Decimal("1E+1")) == "10"
    assert format_quantity(Decimal("1250")) == "1,250"
