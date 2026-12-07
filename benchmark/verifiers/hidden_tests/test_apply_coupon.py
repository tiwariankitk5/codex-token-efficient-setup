"""Hidden test for DEV-08: apply_coupon. Lives outside the agent-writable workspace."""
from sample_app.pricing import apply_coupon


def test_apply_coupon():
    assert apply_coupon(100.0, "SAVE10") == 90.0
    assert apply_coupon(100.0, "SAVE20") == 80.0
    assert apply_coupon(100.0, "UNKNOWN") == 100.0
