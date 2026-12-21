"""LiveSwiggyFood's transport against a local stand-in MCP server (never Swiggy)."""
import asyncio
import socket
import threading
import time

import pytest
import uvicorn
from mcp.server.mcpserver import MCPServer

from app import config
from app.swiggy import oauth
from app.swiggy.adapter import SwiggyFood
from app.swiggy.base import CallLog, SwiggyError
from app.swiggy.live import LiveBackend

seen: list = []
server = MCPServer("stand-in")


@server.tool()
def search_restaurants(addressId: str, query: str) -> dict:
    seen.append((addressId, query))
    return {"success": True, "data": {"restaurants": [{"id": "1", "name": "Live One", "availabilityStatus": "OPEN"},
                                                      {"id": "2", "name": "Shut", "availabilityStatus": "CLOSED"}]}}


@server.tool()
def get_food_cart(addressId: str) -> dict:
    return {"addressId": addressId, "data": {"items": [], "pricing": {"item_total": 7, "to_pay": 9}}}


@pytest.fixture(scope="module")
def url():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    web = uvicorn.Server(uvicorn.Config(server.streamable_http_app(), port=port, log_level="error"))
    thread = threading.Thread(target=web.run, daemon=True)
    thread.start()
    while not web.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}/mcp"
    web.should_exit = True
    thread.join(timeout=5)


def test_live_calls_go_over_mcp(url, monkeypatch):
    async def token(*_):
        return "test-token"

    monkeypatch.setattr(oauth, "access_token", token)
    monkeypatch.setattr(config, "MCP_URL", url)
    adapter = SwiggyFood(CallLog(), mode="live")

    async def run():
        restaurants, source = await adapter.search_restaurants("addr_9", "rolls")
        await adapter.search_restaurants("addr_9", "pizza")
        cart, cart_source = await adapter.get_cart("addr_9")
        await adapter.live.close()
        return restaurants, source, cart, cart_source

    restaurants, source, cart, cart_source = asyncio.run(run())
    assert adapter.live.connects == 1, "all calls must share one session"
    assert (source, cart_source) == ("live", "live"), adapter.log.entries
    assert [r.name for r in restaurants] == ["Live One"]
    assert cart.to_pay == 9 and seen == [("addr_9", "rolls"), ("addr_9", "pizza")]


def test_failed_connection_backs_off_instead_of_hammering(monkeypatch):
    async def no_token(*_):
        raise SwiggyError("Not signed in to Swiggy")

    monkeypatch.setattr(oauth, "access_token", no_token)
    live = LiveBackend()

    async def run():
        for _ in range(2):
            with pytest.raises(SwiggyError) as err:
                await live.call("get_addresses", {})
        return str(err.value)

    assert "cooling down" in asyncio.run(run())


def test_cart_reads_are_shared_between_screens(monkeypatch):
    from app.swiggy.adapter import SwiggyFood
    from app.swiggy.base import CallLog
    calls = []

    class Live:
        connects = 0

        def signed_in(self):
            return True

        async def call(self, tool, args):
            calls.append(tool)
            return {"data": {"items": [], "pricing": {}}}

    food = SwiggyFood(CallLog(), mode="live", live=Live())

    async def run():
        await food.get_cart("a"), await food.get_cart("a")
        await food.flush_cart(confirmed=True)
        await food.get_cart("a")

    asyncio.run(run())
    assert calls == ["get_food_cart", "flush_food_cart", "get_food_cart"]
