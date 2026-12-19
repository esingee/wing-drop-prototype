"""A waiver pays for itself when C - B/N >= F."""
import math


def break_even_n(c: float, b: float, f: float) -> int | None:
    if c <= f:
        return None
    return max(1, math.ceil(b / (c - f) - 1e-9))


def snapshot(c: float, b: float, fees_waived: list[float], rider_capacity: int) -> dict:
    orders = len(fees_waived)
    trips = math.ceil(orders / rider_capacity) if orders else 0
    n = orders / trips if trips else 0
    f = sum(fees_waived) / orders if orders else 0
    saving = c - b / n if n else None
    return {
        "c": c, "b": b, "f": round(f, 1), "n": round(n, 1), "orders": orders, "trips": trips,
        "saving_per_order": round(saving, 1) if saving is not None else None,
        "passes": saving is not None and saving >= f - 1e-9,
        "break_even_n": break_even_n(c, b, f),
    }
