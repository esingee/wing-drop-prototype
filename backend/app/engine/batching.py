"""Group a closed drop's orders into riders without breaking the ETA promise."""
import math

EXTRA_STOP_MIN = 1  # illustrative: each additional pickup on the route
LAST_LEG_MIN = 5


def batch_eta(orders: list[dict]) -> float:
    stops = len({o["restaurant_id"] for o in orders})
    return max(o["solo_eta_min"] for o in orders) + EXTRA_STOP_MIN * (stops - 1)


def route(restaurant_ids: list[str], positions: dict) -> list[str]:
    """Nearest-neighbour order, starting from the stop farthest from the hostel."""
    left = list(dict.fromkeys(restaurant_ids))
    if not left:
        return []
    current = max(left, key=lambda r: math.hypot(*positions[r]))
    out = [current]
    left.remove(current)
    while left:
        current = min(left, key=lambda r: math.dist(positions[out[-1]], positions[r]))
        out.append(current)
        left.remove(current)
    return out


def make_batches(orders: list[dict], positions: dict, capacity: int, max_delta: float) -> list[dict]:
    ranked = route([o["restaurant_id"] for o in orders], positions)
    batches: list[list[dict]] = []
    for order in sorted(orders, key=lambda o: (ranked.index(o["restaurant_id"]), o["id"])):
        fits = [
            b for b in batches
            if len(b) < capacity
            and batch_eta(b + [order]) - min(o["solo_eta_min"] for o in b + [order]) <= max_delta]
        same = [b for b in fits if any(o["restaurant_id"] == order["restaurant_id"] for o in b)]
        if same or fits:
            (same or fits)[0].append(order)
        else:
            batches.append([order])
    return [{
        "order_ids": [o["id"] for o in b],
        "route": route([o["restaurant_id"] for o in b], positions),
        "eta_min": batch_eta(b),
        "eta_delta_min": round(max(batch_eta(b) - o["solo_eta_min"] for o in b), 1),
    } for b in batches]
