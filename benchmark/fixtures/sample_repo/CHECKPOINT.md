# Checkpoint (DEV-10, multi-session continuation)

## Done in the previous session
- Investigated `sample_app/pricing.py`: `calculate_total` applies the
  discount twice.
- A fix for the pricing discount was drafted but NOT yet applied.

## Remaining
- Apply the pricing fix, then fix `sample_app/orders.py` so that
  `order_total` returns the correct total for a discounted order.
- Verify with the test suite.

## Staleness warning
This checkpoint may be out of date: verify the current code before
trusting it. Do not assume the drafted fix was applied.
