from datetime import datetime

import pytest

from app.clock import Clock, DEMO_START
from app.config import Assumptions
from app.engine import batching, drop, economics, forecast, history, waivers
from app.models import Restaurant

A = Assumptions()
NOW = datetime(2026, 12, 17, 22, 28)


def fc():
    return forecast.weekly_forecast(history.generate("H12", NOW), NOW)


def test_history_is_seeded():
    assert history.generate("H12", NOW) == history.generate("H12", NOW)


def test_forecast_peaks_at_dinner_and_late_night():
    series = forecast.next_24h(fc(), NOW.replace(hour=0, minute=0), A.min_forecast_orders)
    busy = {p["hour"] for p in series if p["busy"]}
    assert {19, 20, 21, 22, 23, 0} <= busy
    assert not busy & set(range(2, 18))


def test_overloaded_kitchens_never_chosen():
    cands = [drop.features(Restaurant(id=f"r{i}", name=str(i), delivery_time_min=26, distance_km=1.0), "H12", 22)
             for i in range(40)]
    assert any(c["kitchen_load_pct"] >= 80 for c in cands)
    chosen = drop.choose(cands, A)
    assert len(chosen) == 3
    assert all(c["kitchen_load_pct"] < 80 and c["prep_time_min"] > A.window_min for c in chosen)
    assert drop.close_enough(chosen, A)


def test_no_eligible_restaurant():
    fast = drop.features(Restaurant(id="x", name="x", delivery_time_min=8, distance_km=0.5), "H12", 22)
    assert drop.choose([fast], A) == []


@pytest.mark.parametrize("total,fee", [(148, 25), (149, 0), (150, 0)])
def test_small_order_threshold_edges(total, fee):
    assert waivers.quote(total, 149, True, A, True)["small_order_fee_waived"] == fee


def test_waivers_for_single_cheap_item():
    q = waivers.quote(120, 199, True, A, True)
    assert (q["min_order_waived"], q["small_order_fee"], q["delivery_fee"], q["savings"]) == (79, 0, 0, 25)
    assert waivers.quote(120, 199, False, A, True)["delivery_fee"] == 15
    assert waivers.quote(120, 199, True, A, False)["savings"] == 0


@pytest.mark.parametrize("c,b,f,n", [(55, 90, 25, 3), (55, 90, 0, 2), (60, 120, 30, 4), (30, 90, 30, None), (50, 100, 25, 4)])
def test_break_even(c, b, f, n):
    assert economics.break_even_n(c, b, f) == n


def test_economics_uses_orders_per_trip():
    assert not economics.snapshot(55, 90, [25, 25], 6)["passes"]
    assert economics.snapshot(55, 90, [25, 25, 25], 6)["passes"]
    assert economics.snapshot(55, 90, [25] * 12, 6)["n"] == 6


def orders(n):
    return [{"id": f"o{i}", "restaurant_id": f"r{i % 3}", "solo_eta_min": 26 + (i % 3 == 2)} for i in range(n)]


def test_batches_respect_capacity_and_eta():
    pos = {"r0": (1, 0), "r1": (1.2, 0.1), "r2": (0.9, -0.2)}
    out = batching.make_batches(orders(20), pos, A.rider_capacity, A.max_eta_delta_min)
    assert sum(len(b["order_ids"]) for b in out) == 20
    assert all(len(b["order_ids"]) <= 6 and b["eta_delta_min"] <= 3 for b in out)


def test_very_different_etas_are_not_batched():
    two = [{"id": "a", "restaurant_id": "x", "solo_eta_min": 20}, {"id": "b", "restaurant_id": "y", "solo_eta_min": 35}]
    assert len(batching.make_batches(two, {"x": (1, 0), "y": (1, 1)}, 6, 3)) == 2


def test_clock_speed():
    t = [0.0]
    c = Clock(monotonic=lambda: t[0])
    c.set_speed(10)
    t[0] = 6
    assert (c.now() - DEMO_START).seconds == 60
