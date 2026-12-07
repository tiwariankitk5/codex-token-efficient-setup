"""Tests for the sample app fixture.

DEV-05 expects test_pricing_discount to pass after the fix.
DEV-06 / DEV-10 expect test_orders_total to pass after the fix.
HOLD-03 expects test_reserve_negative to pass after the fix.
These tests FAIL on the starting fixture by design.
"""
from sample_app.pricing import calculate_total
from sample_app.orders import order_total
from sample_app.inventory import reserve_stock


def test_pricing_discount():
    assert calculate_total(10.0, 3, discount=0.1) == 27.0


def test_pricing_no_discount():
    assert calculate_total(10.0, 3) == 30.0


def test_orders_total():
    assert order_total(10.0, 3, discount=0.1) == 27.0


def test_reserve_negative():
    # Reserving more than available must not return negative stock.
    assert reserve_stock(2, 5) >= 0
