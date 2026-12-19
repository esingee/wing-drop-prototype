from ..config import Assumptions

STANDARD_DELIVERY_FEE = 35  # illustrative, solo orders by non-members


def quote(item_total: float, restaurant_min: int, is_one: bool, a: Assumptions, in_drop: bool) -> dict:
    """The minimum-order shortfall is a gap, not a fee, so it is not counted as savings."""
    small = a.small_order_fee if 0 < item_total < a.small_order_threshold else 0
    shortfall = max(0, restaurant_min - item_total) if item_total else 0
    if in_drop:
        delivery = 0 if is_one else a.reduced_delivery_fee
    else:
        delivery = 0 if is_one else STANDARD_DELIVERY_FEE
    return {
        "in_drop": in_drop,
        "restaurant_min": restaurant_min,
        "min_order_waived": shortfall if in_drop else 0,
        "min_order_shortfall": 0 if in_drop else shortfall,
        "small_order_fee": 0 if in_drop else small,
        "small_order_fee_waived": small if in_drop else 0,
        "delivery_fee": delivery,
        "swiggy_one_student": is_one,
        "savings": small if in_drop else 0,
    }
