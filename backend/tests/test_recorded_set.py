"""If a recorded set exists, a drop must be possible from it."""
import pytest

from app import config
from app.config import Assumptions
from app.engine import drop
from app.swiggy import mapping
from app.swiggy.fixture import FixtureBackend

pytestmark = pytest.mark.skipif(not (config.FIXTURES_DIR / "recorded.json").exists(), reason="no recorded fixtures")


def test_recorded_set_makes_a_drop(monkeypatch):
    monkeypatch.delenv("WINGDROP_FIXTURE_SET", raising=False)
    fixture = FixtureBackend()
    found = {r.id: r for q in config.SEARCH_QUERIES for r in mapping.restaurants(fixture.call("search_restaurants", {"query": q}))}
    assert len(found) >= 3
    for hour in (19, 22, 0):
        chosen = drop.choose([drop.features(r, "H12", hour) for r in found.values()], Assumptions())
        assert len(chosen) >= 2, f"no drop possible at hour {hour}"
        for c in chosen:
            assert mapping.menu(fixture.call("get_restaurant_menu", {"restaurantId": c["id"]})).categories
