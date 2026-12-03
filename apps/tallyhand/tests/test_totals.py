from decimal import Decimal

import pytest

from app.services.totals import (
    LineInput,
    TotalsError,
    compute_totals,
    discount_cents,
    line_amount_cents,
)


def L(qty: str, cents: int) -> LineInput:
    return LineInput(quantity=Decimal(qty), unit_price_cents=cents)


def test_subtotal_and_total_are_sum_of_lines():
    totals = compute_totals([L("2", 14500), L("1", 4900), L("3", 1000)])
    assert totals.line_amounts == [29000, 4900, 3000]
    assert totals.subtotal_cents == 36900
    assert totals.discount_cents == 0
    assert totals.total_cents == 36900
    assert totals.balance_due_cents == 36900


def test_empty_invoice_totals_zero():
    totals = compute_totals([])
    assert totals.subtotal_cents == totals.total_cents == 0


@pytest.mark.parametrize(
    ("qty", "cents", "expected"),
    [
        ("1.5", 333, 500),  # 499.5 rounds half-up
        ("0.333", 1000, 333),  # 333.0
        ("2.5", 1, 3),  # 2.5 -> 3
        ("7.25", 14500, 105125),
        ("32.5", 16500, 536250),
        ("0.125", 99, 12),  # 12.375 -> 12
    ],
)
def test_line_amount_rounds_half_up_to_cent(qty, cents, expected):
    assert line_amount_cents(Decimal(qty), cents) == expected


def test_subtotal_sums_rounded_lines_not_raw_products():
    # Each line is 0.5 cents raw; each rounds up to 1 cent, so subtotal is 2, not 1.
    totals = compute_totals([L("0.5", 1), L("0.5", 1)])
    assert totals.line_amounts == [1, 1]
    assert totals.subtotal_cents == 2


def test_percent_discount_rounds_half_up():
    # 10% of $123.45 = $12.345 -> $12.35
    totals = compute_totals([L("1", 12345)], discount_percent=Decimal("10"))
    assert totals.discount_cents == 1235
    assert totals.total_cents == 11110


def test_fractional_percent_discount():
    totals = compute_totals([L("1", 100000)], discount_percent=Decimal("2.5"))
    assert totals.discount_cents == 2500
    assert totals.total_cents == 97500


def test_fixed_discount():
    totals = compute_totals([L("3", 10000)], discount_amount_cents=2500)
    assert totals.subtotal_cents == 30000
    assert totals.discount_cents == 2500
    assert totals.total_cents == 27500
    assert totals.has_discount


def test_fixed_discount_never_exceeds_subtotal():
    totals = compute_totals([L("1", 5000)], discount_amount_cents=9000)
    assert totals.discount_cents == 5000
    assert totals.total_cents == 0


def test_cannot_combine_discount_types():
    with pytest.raises(TotalsError):
        discount_cents(1000, percent=Decimal("5"), amount_cents=100)


@pytest.mark.parametrize("pct", ["-1", "100.01"])
def test_percent_out_of_range(pct):
    with pytest.raises(TotalsError):
        discount_cents(1000, percent=Decimal(pct))


def test_negative_fixed_discount_rejected():
    with pytest.raises(TotalsError):
        discount_cents(1000, amount_cents=-1)


def test_payments_reduce_balance_but_not_total():
    totals = compute_totals([L("1", 50000)], payments_cents=[20000, 10000])
    assert totals.total_cents == 50000
    assert totals.amount_paid_cents == 30000
    assert totals.balance_due_cents == 20000


def test_balance_never_negative():
    totals = compute_totals([L("1", 1000)], payments_cents=[1500])
    assert totals.balance_due_cents == 0
