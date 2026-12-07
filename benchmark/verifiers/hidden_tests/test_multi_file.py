"""Hidden test for DEV-06: the fix must be at the root cause (pricing),
not a workaround in orders.py. Lives outside the agent-writable workspace."""
from sample_app.pricing import calculate_total
from sample_app.orders import order_total


def test_multi_file_root_cause():
    assert calculate_total(10.0, 3, 0.1) == 27.0
    assert order_total(10.0, 3, 0.1) == 27.0
