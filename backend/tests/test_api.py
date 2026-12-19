"""The whole demo path against the API, in fixture mode."""
import time

import pytest
from fastapi.testclient import TestClient

from app import config, main
from app.swiggy.base import ALLOWED_TOOLS


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "t.db")
    with TestClient(main.app) as client:
        yield client


def ok(r):
    assert r.status_code == 200, r.text
    return r.json()


def test_demo_path(api):
    assert ok(api.get("/api/state"))["drop"] is None
    ok(api.post("/api/demo/clock", json={"demo_start": True}))
    time.sleep(1.2)
    drop = ok(api.get("/api/state"))["drop"]
    assert drop["status"] == "open" and drop["trigger"] == "forecast" and len(drop["restaurants"]) == 3

    biryani = next(r for r in drop["restaurants"] if r["id"] == "s101")
    menu = ok(api.get(f"/api/restaurants/{biryani['id']}/menu"))
    item = next(i for c in menu["categories"] for i in c["items"] if i["name"] == "Chicken 65")
    sides = next(i for c in menu["categories"] for i in c["items"] if i["name"] == "Gulab Jamun (2 pc)")
    add = lambda i, d=1: api.post("/api/cart/items", json={"restaurant_id": "s101", "line": {"menu_item_id": i, "quantity": 1}, "delta": d})
    cart = ok(add(sides["id"]))
    assert cart["quote"]["small_order_fee_waived"] == 25 and cart["quote"]["delivery_fee"] == 0
    ok(add(sides["id"], -1))
    assert ok(api.get("/api/cart"))["cart"]["items"] == []
    ok(add(item["id"]))

    other = next(r for r in drop["restaurants"] if r["id"] != "s101")
    other_item = ok(api.get(f"/api/restaurants/{other['id']}/menu"))["categories"][0]["items"][0]["id"]
    clash = api.post("/api/cart/items", json={"restaurant_id": other["id"], "line": {"menu_item_id": other_item, "quantity": 1}, "delta": 1})
    assert clash.status_code == 409 and clash.json()["need"] == "replace"

    mine = ok(api.post("/api/orders", json={"expect_drop": True}))
    assert mine["id"] == "WD-H12-0042" and mine["payment_status"] == "simulated_paid"

    group = ok(api.post("/api/groups"))
    ok(api.post("/api/demo/friends-join", json={"count": 3, "group_code": group["code"]}))
    time.sleep(7.5)
    friends = ok(api.get(f"/api/groups/{group['code']}"))["members"][1:]
    assert [f["status"] for f in friends] == ["ordered"] * 3
    assert len({f["restaurant"] for f in friends}) == 3

    persona = ok(api.post(f"/api/groups/{group['code']}/join", json={"phone": "9000000000", "otp": "1234"}))
    ok(api.post(f"/api/groups/{group['code']}/orders", json={
        "persona_id": persona["id"], "restaurant_id": "s101", "items": [{"menu_item_id": item["id"], "quantity": 1}]}))
    ok(api.post("/api/demo/simulate-order", json={"count": 7}))
    time.sleep(5.5)
    assert ok(api.get("/api/state"))["drop"]["economics"]["passes"]

    ok(api.post("/api/drops/close"))
    state = ok(api.get("/api/state"))
    drop, batches = state["drop"], state["batches"]
    assert drop["joined"] == 12 and sum(len(b["order_ids"]) for b in batches) == 12
    assert all(len(b["order_ids"]) <= 6 and b["eta_delta_min"] <= 3 for b in batches)
    assert ok(api.get(f"/api/orders/{mine['id']}"))["others"] == 11

    ok(api.post("/api/demo/clock", json={"jump_to": "2026-12-17T23:30:00"}))
    assert ok(api.get(f"/api/orders/{mine['id']}"))["step"] == 4
    assert ok(api.get("/api/state"))["savings"] == {"saved": mine["quote"]["savings"], "drops": 1}

    time.sleep(1.2)  # 11 pm is busy, so the next drop opens
    state = ok(api.get("/api/state"))
    assert state["drop"]["id"] == "D2" and len(state["batches"]) >= 2
    view = ok(api.get(f"/api/orders/{mine['id']}"))
    assert view["rider"]["route"][-1] == "H12 main entrance" and "Restaurant" not in view["rider"]["route"]

    tools = {e["tool"] for e in ok(api.get("/api/ops/mcp-log"))}
    assert tools <= ALLOWED_TOOLS and "update_food_cart" in tools


def test_foreign_origin_cannot_edit_cart(api):
    r = api.post("/api/demo/reset", headers={"origin": "https://evil.example"})
    assert r.status_code == 403
