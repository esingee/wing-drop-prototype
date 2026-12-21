"""SwiggyFood adapter: allowlist -> backend (live or fixture) -> log -> mapping."""
import time

from .. import config
from ..models import CartLine
from . import mapping, oauth
from .base import CallLog, ForbiddenToolError, SwiggyError, check_allowed
from .fixture import FixtureBackend
from .live import LiveBackend

MUTATING = {"update_food_cart", "flush_food_cart"}


class _NoLive:
    """Hosted build: there is no live client to call, and no token file is ever read."""
    connects = 0

    async def call(self, tool, args):
        raise SwiggyError("Live Swiggy is switched off on this site")

    async def close(self):
        pass


class SwiggyFood:
    def __init__(self, log: CallLog, mode: str = config.DEFAULT_MODE, live=None, fixture=None):
        self.log = log
        self.mode = mode
        self.live = live or (_NoLive() if config.HOSTED else LiveBackend())
        self.fixture = fixture or FixtureBackend()
        self.last_source = mode

    def set_mode(self, mode: str):
        if mode not in ("live", "fixture"):
            raise ValueError("mode must be live or fixture")
        if mode == "live" and config.HOSTED:
            raise SwiggyError("Live Swiggy is switched off on this site")
        self.mode = mode

    async def call(self, tool: str, args: dict, confirmed: bool = False) -> tuple[dict, str]:
        check_allowed(tool, confirmed)  # before anything is sent
        args = {k: v for k, v in args.items() if v is not None}
        started = time.monotonic()
        ms = lambda: int((time.monotonic() - started) * 1000)
        if self.mode == "live":
            try:
                data = await self.live.call(tool, args)
                self.log.add("live", tool, args, True, ms())
                return data, "live"
            except ForbiddenToolError:
                raise
            except Exception as exc:  # network, auth, 4xx/5xx, timeout
                message = str(exc) or type(exc).__name__
                self.log.add("live", tool, args, False, ms(), message)
                # Never pretend a real-cart change happened by writing to the fixture cart.
                if tool in MUTATING or tool == "get_food_cart":
                    raise SwiggyError(f"Swiggy cart unavailable: {message}")
                source = "fallback"
        else:
            source, message = "fixture", None
        try:
            data = self.fixture.call(tool, args)
        except SwiggyError as exc:
            self.log.add(source, tool, args, False, ms(), str(exc))
            if message:  # the live failure is the real cause
                raise SwiggyError(f"Swiggy MCP unavailable: {message}")
            raise
        self.log.add(source, tool, args, True, ms())
        return data, source

    async def get_addresses(self):
        data, source = await self.call("get_addresses", {})
        return mapping.addresses(data), source

    async def search_restaurants(self, address_id: str, query: str):
        data, source = await self.call("search_restaurants", {"addressId": address_id, "query": query})
        return mapping.restaurants(data), source

    async def get_restaurant_menu(self, restaurant_id: str, address_id: str, page: int | None = None):
        data, source = await self.call("get_restaurant_menu", {
            "restaurantId": restaurant_id, "addressId": address_id, "page": page, "pageSize": 8})
        return mapping.menu(data), source

    async def search_menu(self, restaurant_id: str, query: str, address_id: str):
        data, source = await self.call("search_menu", {
            "restaurantIdOfAddedItem": restaurant_id, "query": query, "addressId": address_id})
        return mapping.search_items(data, restaurant_id), source

    async def update_cart(self, restaurant_id: str, items: list[CartLine], address_id: str, restaurant_name: str | None = None):
        await self.call("update_food_cart", {
            "restaurantId": restaurant_id, "restaurantName": restaurant_name, "addressId": address_id,
            "cartItems": [mapping.cart_line_args(i) for i in items]})

    async def get_cart(self, address_id: str):
        data, source = await self.call("get_food_cart", {"addressId": address_id})
        return mapping.cart(data), source

    async def get_payment_options(self, address_id: str):
        data, source = await self.call("get_payment_options", {"addressId": address_id})
        return mapping.payment_options(data), source

    async def flush_cart(self, confirmed: bool):
        await self.call("flush_food_cart", {}, confirmed=confirmed)

    def status(self):
        return {"mode": self.mode, "signed_in": False if config.HOSTED else oauth.signed_in(),
                "recorded": self.fixture.is_recorded, "hosted": config.HOSTED}
