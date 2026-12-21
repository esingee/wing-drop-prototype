"""The whole demo path against the API, in fixture mode."""
import time

import pytest
from fastapi.testclient import TestClient

from app import config, main
from app.swiggy.base import ALLOWED_TOOLS


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setenv("WINGDROP_FIXTURE_SET", "sample")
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
    assert [(o["id"], o["restaurant_id"]) for o in ok(api.get("/api/orders"))] == [(mine["id"], "s101")]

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


class LiveAddresses:
    async def call(self, tool, args):
        return {"addresses": [{"id": "a1", "addressTag": "Home", "addressLine": "Flat 3, Powai, Mumbai"}]}


def test_header_follows_selected_address(api):
    assert ok(api.get("/api/state"))["delivery"]["label"] == "H12 main entrance"
    main.svc.swiggy.live = LiveAddresses()
    ok(api.post("/api/mode", json={"mode": "live"}))
    assert ok(api.get("/api/state"))["delivery"]["label"] == "No address selected"
    ok(api.get("/api/addresses"))
    ok(api.post("/api/addresses/select", json={"address_id": "a1"}))
    assert ok(api.get("/api/state"))["delivery"]["label"] == "Home · Powai, Mumbai"


def test_jumping_away_closes_the_open_drop(api):
    ok(api.post("/api/drops/open"))
    ok(api.post("/api/demo/clock", json={"jump_to": "2026-12-17T19:00:00"}))
    time.sleep(1.2)
    drop = ok(api.get("/api/state"))["drop"]
    assert drop["id"] == "D2" and drop["opens_at"].startswith("2026-12-17T19:00")


@pytest.fixture
def hosted(monkeypatch):
    monkeypatch.setattr(config, "HOSTED", True)
    from app.swiggy import oauth

    def forbidden(*a, **k):
        raise AssertionError("hosted build touched Swiggy credentials")

    monkeypatch.setattr(oauth, "signed_in", forbidden)
    monkeypatch.setattr(oauth, "access_token", forbidden)
    with TestClient(main.app, base_url="https://wingdrop.example.com") as one, \
         TestClient(main.app, base_url="https://wingdrop.example.com") as two:
        yield one, two


def test_hosted_cannot_reach_swiggy(hosted):
    a, _ = hosted
    assert a.post("/api/mode", json={"mode": "live"}).status_code == 400
    for path in ("/api/auth/login", "/api/auth/status", "/api/auth/logout", "/auth/callback"):
        assert a.request("GET" if path != "/api/auth/logout" else "POST", path).status_code == 404
    assert a.post("/api/demo/reset-swiggy-cart").status_code == 404
    state = ok(a.get("/api/state"))
    assert state["swiggy"] == {"mode": "fixture", "signed_in": False, "recorded": False, "hosted": True}
    ok(a.get("/api/restaurants"))
    ok(a.get("/api/cart"))
    assert {e["mode"] for e in main.rooms[a.cookies["wd_room"]].log.entries} <= {"fixture"}


def test_hosted_rooms_are_private_and_invites_cross(hosted):
    a, b = hosted
    ok(a.post("/api/demo/clock", json={"demo_start": True}))
    ok(a.post("/api/drops/open"))
    assert ok(a.get("/api/state"))["drop"]["status"] == "open"
    assert ok(b.get("/api/state"))["drop"] is None, "visitors must not share a demo"
    code = ok(a.post("/api/groups"))["code"]
    assert b.get(f"/api/groups/{code}").status_code == 404           # no cookie link, no room
    assert ok(b.get(f"/api/groups/{code}", headers={"x-invite": code}))["code"] == code
    assert b.get("/api/state", headers={"x-invite": code}).json()["drop"]["status"] == "open"


def test_hosted_refuses_other_origins_but_not_its_own(hosted):
    a, _ = hosted
    assert a.post("/api/demo/reset", headers={"origin": "https://evil.example"}).status_code == 403
    assert a.post("/api/demo/reset", headers={"origin": "https://wingdrop.example.com"}).status_code == 200


def test_local_still_refuses_foreign_hosts(api):
    assert api.get("/api/health", headers={"host": "wingdrop.example.com"}).status_code == 403
