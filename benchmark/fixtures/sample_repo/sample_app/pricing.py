"""Pricing helpers. Starting state: calculate_total applies the
discount twice (bug for DEV-05). apply_coupon is not implemented
(feature for DEV-08). TAX_RATE is a magic number (refactoring for
DEV-09).
"""


def calculate_total(unit_price, quantity, discount=0.0):
    """Return the total for quantity items at unit_price, less discount.

    discount is a fraction (0.0-1.0). BUG: the discount is applied
    twice, so a 10% discount removes ~19% of the price.
    """
    subtotal = unit_price * quantity
    discounted = subtotal * (1 - discount)
    return round(discounted * (1 - discount), 2)


def format_price(amount):
    """Format an amount as a price string, e.g. 12.5 -> '$12.50'."""
    return f"${amount:.2f}"


def apply_coupon(total, coupon):
    """Apply a coupon code to a total. Not implemented yet (DEV-08)."""
    raise NotImplementedError("apply_coupon is not implemented yet")
