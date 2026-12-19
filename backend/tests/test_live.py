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
from app.swiggy.base import CallLog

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
    async def token():
        return "test-token"

    monkeypatch.setattr(oauth, "access_token", token)
    monkeypatch.setattr(config, "MCP_URL", url)
    adapter = SwiggyFood(CallLog(), mode="live")

    async def run():
        restaurants, source = await adapter.search_restaurants("addr_9", "rolls")
        cart, cart_source = await adapter.get_cart("addr_9")
        return restaurants, source, cart, cart_source

    restaurants, source, cart, cart_source = asyncio.run(run())
    assert (source, cart_source) == ("live", "live"), adapter.log.entries
    assert [r.name for r in restaurants] == ["Live One"]
    assert cart.to_pay == 9 and seen == [("addr_9", "rolls")]
