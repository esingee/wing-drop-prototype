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
    def signed_in(self):
        return True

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
    assert state["swiggy"] == {"mode": "fixture", "signed_in": False, "recorded": False, "hosted": True, "signin": False}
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


# ---- public build with visitors signing in to their own Swiggy account ----

@pytest.fixture
def signin(monkeypatch):
    from urllib.parse import parse_qs, urlparse
    from app.swiggy import oauth
    monkeypatch.setattr(config, "HOSTED", True)
    monkeypatch.setattr(config, "HOSTED_SIGNIN", True)
    monkeypatch.setattr(config, "REDIRECT_URI", "https://wingdrop.example.com/auth/callback")
    oauth._pending.clear()

    async def register():
        return "cid"

    async def tokens(body):
        return {"access_token": "tok-" + body["code"], "refresh_token": "r", "expires_in": 3600}

    def nowhere(self, token):
        raise AssertionError("a visitor's token was written to disk")

    monkeypatch.setattr(oauth, "_register", register)
    monkeypatch.setattr(oauth, "_token_request", tokens)
    monkeypatch.setattr(oauth.FileStore, "set", nowhere)
    with TestClient(main.app, base_url="https://wingdrop.example.com", follow_redirects=False) as a, \
         TestClient(main.app, base_url="https://wingdrop.example.com", follow_redirects=False) as b:
        def login(client, code):
            go = client.get("/api/auth/login")
            assert go.status_code in (302, 307)
            state = parse_qs(urlparse(go.headers["location"]).query)["state"][0]
            return state, lambda c=client, s=None: c.get("/auth/callback", params={"code": code, "state": s or state})
        yield a, b, login


def live_stub(room):
    """Stands in for Swiggy's servers; records what a visitor's room would send."""
    from app.swiggy.fixture import FixtureBackend
    fx, sent = FixtureBackend(), []

    async def call(tool, args):
        sent.append(tool)
        return fx.call(tool, args)

    room.swiggy.live.call = call
    return sent


def test_each_visitor_signs_in_separately(signin):
    a, b, login = signin
    assert ok(a.get("/api/state"))["swiggy"]["signin"] is True
    state, finish = login(a, "A")
    assert finish().headers["location"].endswith("/demo?signin=ok")
    assert ok(a.get("/api/state"))["swiggy"]["signed_in"] is True
    assert ok(b.get("/api/state"))["swiggy"]["signed_in"] is False, "one visitor's sign-in must not sign in another"
    assert b.post("/api/mode", json={"mode": "live"}).status_code == 400
    # B cannot finish a sign-in that A started
    assert login(b, "B")[1](s=state).headers["location"].endswith("signin=failed")
    assert ok(b.get("/api/state"))["swiggy"]["signed_in"] is False
    ok(a.post("/api/auth/logout"))
    assert ok(a.get("/api/state"))["swiggy"] == {"mode": "fixture", "signed_in": False, "recorded": False, "hosted": True, "signin": True}


def test_signed_in_visitor_reads_live_but_cart_stays_simulated(signin):
    a, _, login = signin
    login(a, "A")[1]()
    sent = live_stub(main.rooms[a.cookies["wd_room"]])
    ok(a.post("/api/mode", json={"mode": "live"}))
    pick = ok(a.get("/api/addresses"))["addresses"][0]["id"]
    ok(a.post("/api/addresses/select", json={"address_id": pick}))
    rid = ok(a.get("/api/restaurants"))["items"][0]["id"]
    menu = ok(a.get(f"/api/restaurants/{rid}/menu"))
    item = menu["categories"][0]["items"][0]
    cart = ok(a.post("/api/cart/items", json={"restaurant_id": rid, "line": {"menu_item_id": item["id"], "quantity": 1}, "delta": 1}))
    assert cart["source"] == "simulated" and cart["cart"]["items"][0]["name"] == item["name"]
    assert "update_food_cart" not in sent and "get_food_cart" not in sent, "the real cart must not be touched"
    assert {"search_restaurants", "get_restaurant_menu"} <= set(sent)


def test_invite_guests_never_reach_the_hosts_account(signin):
    a, b, login = signin
    login(a, "A")[1]()
    live_stub(main.rooms[a.cookies["wd_room"]])
    ok(a.post("/api/mode", json={"mode": "live"}))
    ok(a.post("/api/addresses/select", json={"address_id": ok(a.get("/api/addresses"))["addresses"][0]["id"]}))
    ok(a.post("/api/demo/clock", json={"demo_start": True}))
    ok(a.post("/api/drops/open"))
    code = ok(a.post("/api/groups"))["code"]
    h = {"x-invite": code}
    assert ok(b.get("/api/state", headers=h))["delivery"]["label"] == "H12 main entrance"
    for method, path in (("GET", "/api/addresses"), ("GET", "/api/cart"), ("GET", "/api/auth/login"),
                         ("POST", "/api/mode"), ("POST", "/api/demo/reset"), ("GET", "/api/ops/mcp-log"), ("POST", "/api/cart/items")):
        r = b.request(method, path, headers=h)
        assert r.status_code == 403, (path, r.text[:200], dict(b.cookies), list(main.rooms))
    assert ok(a.get("/api/state", headers=h))["swiggy"]["signed_in"] is True, "the host's own browser still works"


def test_room_cookie_is_secure_behind_a_proxy(monkeypatch):
    monkeypatch.setattr(config, "HOSTED", True)
    with TestClient(main.app) as c:
        r = c.get("/api/state", headers={"x-forwarded-proto": "https"})
        assert "Secure" in r.headers["set-cookie"]


def test_real_cart_removal_never_sends_zero_quantity(api):
    """Swiggy answers quantity 0 with a 500 and empties a cart only through flush_food_cart (needs a yes)."""
    from app.swiggy.fixture import FixtureBackend
    fx, sent = FixtureBackend(), []

    class Stub:
        connects = 0

        def signed_in(self):
            return True

        async def call(self, tool, args):
            sent.append((tool, args))
            if tool == "update_food_cart" and any(i["quantity"] <= 0 for i in args["cartItems"]):
                raise AssertionError("quantity 0 was sent to Swiggy")
            if tool == "update_food_cart":
                fx.reset_cart()                          # Swiggy takes the whole cart, not a change
            return fx.call(tool, args)

    main.svc.swiggy.live = Stub()
    main.svc.swiggy.fixture.is_recorded = True          # lets sample ids stand in for real ones
    ok(api.post("/api/mode", json={"mode": "live"}))
    ok(api.post("/api/addresses/select", json={"address_id": ok(api.get("/api/addresses"))["addresses"][0]["id"]}))
    items = ok(api.get("/api/restaurants/s101/menu"))["categories"][0]["items"]
    add = lambda it, d, **kw: api.post("/api/cart/items", json={"restaurant_id": "s101", "line": {"menu_item_id": it["id"], "quantity": 1}, "delta": d, **kw})
    ok(add(items[0], 1)), ok(add(items[1], 1))
    ok(add(items[0], -1))                                # one of two: the other is sent alone
    assert [i["menu_item_id"] for i in sent[-2][1]["cartItems"]] == [items[1]["id"]]
    before = len(sent)
    refused = add(items[1], -1)                          # the last one: needs a yes first
    assert refused.status_code == 409 and refused.json()["need"] == "confirm_empty"
    assert all(t != "flush_food_cart" for t, _ in sent[before:])
    ok(add(items[1], -1, confirm_empty=True))
    assert "flush_food_cart" in [t for t, _ in sent[before:]]
    assert ok(api.get("/api/cart"))["cart"]["items"] == []
