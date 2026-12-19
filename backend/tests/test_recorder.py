"""`make fixtures` offline, then the recorded file replayed."""
import asyncio

from app.config import Assumptions
from app.engine import drop
from app.swiggy import mapping
from app.swiggy.fixture import FixtureBackend
from app.swiggy.recorder import record


class FakeLive:
    async def call(self, tool, args):
        if tool == "get_addresses":
            return {"addresses": [{"id": "77", "addressLine": "Room 9, Some Road", "phoneNumber": "9876543210", "addressTag": "Asha room"}]}
        if tool == "search_restaurants":
            start = {"biryani": 0, "rolls": 4, "pizza": 8}[args["query"]]
            return {"restaurants": [{"id": str(i), "name": f"R{i}", "availabilityStatus": "OPEN",
                                     "deliveryTimeMinutes": 26, "distanceKm": 1.0} for i in range(start, start + 4)]}
        if tool == "get_restaurant_menu":
            return {"restaurant": {"id": args["restaurantId"], "name": "R"}, "hasMore": True,
                    "categories": [{"title": "All", "items": [{"id": "i" + args["restaurantId"], "name": "Roll", "price": 100, "hasAddons": True}]}]}
        if tool == "search_menu":
            return {"items": [{"menu_item_id": "i" + args["restaurantIdOfAddedItem"], "name": "Roll", "price": 100}]}
        return {"allMethods": []}


def test_recorded_fixtures_are_redacted_and_replayable(tmp_path):
    asyncio.run(record("77", live=FakeLive(), directory=tmp_path))
    text = (tmp_path / "recorded.json").read_text()
    assert not any(secret in text for secret in ("Room 9", "9876543210", "Asha"))
    fixture = FixtureBackend(tmp_path)
    assert fixture.is_recorded
    found = [r for q in ("biryani", "rolls", "pizza")
             for r in mapping.restaurants(fixture.call("search_restaurants", {"query": q}))]
    assert len(found) == 8
    for r in found:
        menu = mapping.menu(fixture.call("get_restaurant_menu", {"restaurantId": r.id}))
        assert menu.categories and not menu.has_more
    assert len(drop.choose([drop.features(r, "H12", 22) for r in found], Assumptions())) == 3
