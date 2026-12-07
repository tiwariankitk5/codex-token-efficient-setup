"""Hidden test for HOLD-05: cancel_order. Lives outside the agent-writable workspace."""
from sample_app.orders import cancel_order


def test_cancel_order():
    assert cancel_order(5, 3) == 8
    assert cancel_order(0, 2) == 2
