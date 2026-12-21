import asyncio
import json

import pytest

from app.swiggy.adapter import SwiggyFood
from app.swiggy.base import CallLog, ForbiddenToolError, SwiggyError, redact

FORBIDDEN = ["place_food_order", "confirm_order", "check_payment_status", "apply_food_coupon",
             "create_address", "delete_address", "report_error", "search_products", "checkout",
             "book_table", "flush_food_cart"]


class Spy:
    def __init__(self, fail=False):
        self.calls, self.fail = [], fail

    async def call(self, tool, args):
        self.calls.append(tool)
        if self.fail:
            raise SwiggyError("boom 9876543210")
        return {"restaurants": []}


@pytest.mark.parametrize("tool", FORBIDDEN)
@pytest.mark.parametrize("mode", ["live", "fixture"])
def test_forbidden_tool_raises_before_any_request(tool, mode):
    spy = Spy()
    adapter = SwiggyFood(CallLog(), mode=mode, live=spy, fixture=spy)
    with pytest.raises(ForbiddenToolError):
        asyncio.run(adapter.call(tool, {}))
    assert spy.calls == [] and adapter.log.entries == []


def test_live_read_failure_falls_back_and_logs():
    adapter = SwiggyFood(CallLog(), mode="live", live=Spy(fail=True))
    restaurants, source = asyncio.run(adapter.search_restaurants("addr_1", "rolls"))
    assert source == "fallback" and restaurants
    assert [(e["mode"], e["ok"]) for e in adapter.log.entries] == [("live", False), ("fallback", True)]
    assert "9876543210" not in adapter.log.entries[0]["error"]


def test_live_cart_failure_never_writes_to_fixture_cart():
    adapter = SwiggyFood(CallLog(), mode="live", live=Spy(fail=True))
    with pytest.raises(SwiggyError):
        asyncio.run(adapter.call("update_food_cart", {"restaurantId": "s101", "cartItems": []}))
    assert adapter.fixture.cart_restaurant is None


def test_redaction():
    out = json.dumps(redact({"addressLine": "Room 4, H12", "phoneNumber": "9876543210",
                             "addressId": "addr_abc123", "note": "call +91 9876543210", "menu_item_id": "9876543210"}))
    assert "Room 4" not in out and "+91" not in out and "addr_abc123" not in out
    assert '"menu_item_id": "9876543210"' in out


def test_cart_shows_swiggy_item_offer():
    from app.swiggy import mapping
    cart = mapping.cart({"data": {"items": [{"menu_item_id": 1, "name": "Veg Parcel", "quantity": 1,
                                             "subtotal": 39, "total": 39, "final_price": 19}],
                                  "pricing": {"item_total": 19}}})
    assert (cart.items[0].total, cart.items[0].original) == (19, 39)
