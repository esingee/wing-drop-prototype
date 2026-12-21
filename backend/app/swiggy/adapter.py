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
    """Public build without sign-in: there is no live client to call, and no token is ever read."""
    connects = 0

    def signed_in(self):
        return False

    async def call(self, tool, args):
        raise SwiggyError("Live Swiggy is switched off on this site")

    async def close(self):
        pass


# On the public site a signed-in visitor reads real restaurants and menus, but the cart is simulated:
# it never touches their real Swiggy cart. These tools are answered here instead of being sent.
CART_TOOLS = {"update_food_cart", "get_food_cart", "flush_food_cart"}


class SwiggyFood:
    def __init__(self, log: CallLog, mode: str = config.DEFAULT_MODE, live=None, fixture=None):
        self.log = log
        self.mode = mode
        if live is None:
            live = (LiveBackend(oauth.MemoryStore()) if config.HOSTED_SIGNIN else _NoLive()) if config.HOSTED else LiveBackend()
        self.live = live
        self.fixture = fixture or FixtureBackend()
        self._cart_seen = None
        self.sim = None  # hosted: cart built from the live menus this visitor has seen
        self.last_source = mode

    def set_mode(self, mode: str):
        if mode not in ("live", "fixture"):
            raise ValueError("mode must be live or fixture")
        if mode == "live" and config.HOSTED and not (config.HOSTED_SIGNIN and self.live.signed_in()):
            raise SwiggyError("Sign in to Swiggy first" if config.HOSTED_SIGNIN else "Live Swiggy is switched off on this site")
        self.mode = mode

    async def call(self, tool: str, args: dict, confirmed: bool = False) -> tuple[dict, str]:
        check_allowed(tool, confirmed)  # before anything is sent
        args = {k: v for k, v in args.items() if v is not None}
        started = time.monotonic()
        ms = lambda: int((time.monotonic() - started) * 1000)
        if self.mode == "live" and config.HOSTED and tool in CART_TOOLS:
            data = self._sim().call(tool, args)
            self.log.add("simulated", tool, args, True, ms())
            return data, "simulated"
        if self.mode == "live":
            try:
                data = await self.live.call(tool, args)
                self.log.add("live", tool, args, True, ms())
                if config.HOSTED:
                    self._remember(tool, args, data)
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

    def _sim(self) -> FixtureBackend:
        if self.sim is None:
            self.sim = FixtureBackend()
            self.sim.data = {"get_restaurant_menu": {}, "search_menu": {}, "get_payment_options": {"allMethods": []}}
        return self.sim

    def _remember(self, tool: str, args: dict, data: dict):
        """Keep the live menus this visitor has seen, so the simulated cart can price their items."""
        if tool == "get_restaurant_menu" and data.get("restaurant"):
            sim, rid = self._sim(), str(args["restaurantId"])
            have = sim.data["get_restaurant_menu"].setdefault(rid, {"restaurant": data["restaurant"], "categories": []})
            have["categories"] += data.get("categories", [])
        elif tool == "search_menu":
            sim = self._sim()
            for item in data.get("items", []):
                rid = str(item.get("restaurant_id") or args.get("restaurantIdOfAddedItem"))
                if item.get("menu_item_id") and rid in sim.data["get_restaurant_menu"]:
                    sim.data["search_menu"].setdefault(rid, []).append(item)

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

    @property
    def real_cart(self) -> bool:
        """True when cart calls go to the user's real Swiggy cart (local live mode)."""
        return self.mode == "live" and not config.HOSTED

    async def update_cart(self, restaurant_id: str, items: list[CartLine], address_id: str, restaurant_name: str | None = None):
        self._cart_seen = None
        if self.real_cart:
            # Swiggy takes the whole intended cart. A quantity of 0 is answered with a 500, so removed items are left out.
            items = [i for i in items if i.quantity > 0]
        await self.call("update_food_cart", {
            "restaurantId": restaurant_id, "restaurantName": restaurant_name, "addressId": address_id,
            "cartItems": [mapping.cart_line_args(i) for i in items]})

    CART_TTL_S = 3  # several screens ask for the cart at once; Swiggy's gateway caps calls per user

    async def get_cart(self, address_id: str):
        hit = self._cart_seen
        if self.real_cart and hit and hit[0] == address_id and time.monotonic() - hit[1] < self.CART_TTL_S:
            return hit[2], hit[3]
        data, source = await self.call("get_food_cart", {"addressId": address_id})
        cart = mapping.cart(data)
        self._cart_seen = (address_id, time.monotonic(), cart, source) if self.real_cart and source == "live" else None
        return cart, source

    async def get_payment_options(self, address_id: str):
        data, source = await self.call("get_payment_options", {"addressId": address_id})
        return mapping.payment_options(data), source

    def sign_out(self):
        oauth.sign_out(getattr(self.live, "store", oauth.DEFAULT))
        if config.HOSTED:
            self.sim = None

    async def flush_cart(self, confirmed: bool):
        self._cart_seen = None
        await self.call("flush_food_cart", {}, confirmed=confirmed)

    def status(self):
        return {"mode": self.mode, "signed_in": self.live.signed_in(),
                "recorded": self.fixture.is_recorded, "hosted": config.HOSTED, "signin": config.HOSTED_SIGNIN or not config.HOSTED}
