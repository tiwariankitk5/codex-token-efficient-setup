"""Inventory helpers."""


def reserve_stock(stock, quantity):
    """Reserve quantity items from stock. Returns the remaining stock.

    BUG (holdout HOLD-03): reserving more than the available stock
    returns a negative number instead of refusing.
    """
    return stock - quantity


def list_low_stock(inventory, threshold=5):
    """Return the names of items with stock below threshold."""
    return [name for name, qty in inventory.items() if qty < threshold]
