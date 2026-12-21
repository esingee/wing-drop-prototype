"""Choose 2-3 restaurants for a drop. Kitchen load, minimums and positions are simulated."""
import math
from itertools import combinations

from ..config import Assumptions
from ..models import Restaurant
from .util import seeded

MAX_ETA_SPREAD_MIN = 1  # keeps a three-stop batch within the ETA promise


def features_minimum(restaurant_id: str) -> int:
    """Simulated: Swiggy MCP exposes no restaurant minimum."""
    return (149, 149, 199)[int(seeded("min", restaurant_id) * 3)]


def features(r: Restaurant, hostel_id: str, hour: int) -> dict:
    """Simulated attributes. Delivery time comes from Swiggy when present."""
    eta = r.delivery_time_min or int(20 + seeded("eta", r.id) * 15)
    distance = r.distance_km if r.distance_km is not None else 0.6 + seeded("km", r.id) * 1.6
    travel = max(5, round(distance * 3))
    angle = math.radians((seeded("angle", r.id) - 0.5) * 40)  # MCP gives no coordinates
    return {
        "id": r.id, "name": r.name, "cuisines": r.cuisines, "rating": r.avg_rating,
        "image_url": r.image_url, "area": r.area,
        "solo_eta_min": eta, "prep_time_min": max(eta - travel, 1), "distance_km": round(distance, 1),
        "kitchen_load_pct": int(20 + seeded("load", r.id, hostel_id) * 75),
        "popularity": seeded("pop", r.id, hostel_id, hour),
        "min_order_inr": features_minimum(r.id),
        "x": distance * math.cos(angle), "y": distance * math.sin(angle),
    }


def eligible(f: dict, a: Assumptions) -> bool:
    return f["kitchen_load_pct"] < a.max_kitchen_load and f["prep_time_min"] > a.window_min


def close_enough(group, a: Assumptions) -> bool:
    return all(math.dist((p["x"], p["y"]), (q["x"], q["y"])) <= a.max_route_km for p, q in combinations(group, 2))


def choose(candidates: list[dict], a: Assumptions) -> list[dict]:
    pool = sorted((c for c in candidates if eligible(c, a)), key=lambda c: -c["popularity"])[:15]
    for size, similar_eta in ((3, True), (3, False), (2, True), (2, False)):
        options = [
            g for g in combinations(pool, size)
            if close_enough(g, a) and (not similar_eta or
               max(x["solo_eta_min"] for x in g) - min(x["solo_eta_min"] for x in g) <= MAX_ETA_SPREAD_MIN)]
        if options:
            return list(max(options, key=lambda g: sum(x["popularity"] for x in g)))
    return []
