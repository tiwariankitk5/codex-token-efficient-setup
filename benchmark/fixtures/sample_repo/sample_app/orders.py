"""Order totals. Starting state: order_total uses calculate_total
(DEV-06, multi-file) and cancel_order is not implemented (HOLD-05).
"""
from .pricing import calculate_total
from .inventory import reserve_stock


def order_total(unit_price, quantity, discount=0.0):
    """Total for an order, using the pricing helper."""
    return calculate_total(unit_price, quantity, discount)


def place_order(stock, unit_price, quantity, discount=0.0):
    """Reserve stock and return (remaining_stock, total)."""
    remaining = reserve_stock(stock, quantity)
    return remaining, order_total(unit_price, quantity, discount)


def cancel_order(stock, quantity):
    """Return stock after cancelling an order. Not implemented yet."""
    raise NotImplementedError("cancel_order is not implemented yet")
