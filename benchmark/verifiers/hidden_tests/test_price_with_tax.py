"""Hidden test for DEV-09: price_with_tax. Lives outside the agent-writable workspace."""
from sample_app.pricing import price_with_tax, TAX_RATE, calculate_total


def test_price_with_tax():
    assert TAX_RATE == 0.2
    assert price_with_tax(100.0) == 120.0
    assert price_with_tax(0.0) == 0.0


def test_calculate_total_unchanged():
    # DEV-09 must not change calculate_total; the double-discount bug
    # is a different task (DEV-05), so the buggy value is expected here.
    assert calculate_total(10.0, 3, 0.1) == 24.3
