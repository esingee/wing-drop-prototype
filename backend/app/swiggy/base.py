"""Protocol, allowlist and the single choke point every Swiggy tool call goes through."""
import json
import re
import time

ALLOWED_TOOLS = frozenset({
    "get_addresses", "search_restaurants", "get_restaurant_menu", "search_menu",
    "update_food_cart", "get_food_cart", "fetch_food_coupons", "get_payment_options",
})
# Mutating. Only reachable through flush_cart(confirmed=True).
CONFIRM_ONLY_TOOLS = frozenset({"flush_food_cart"})


class ForbiddenToolError(RuntimeError):
    pass


class SwiggyError(RuntimeError):
    pass


def check_allowed(tool: str, confirmed: bool = False) -> None:
    if tool in ALLOWED_TOOLS or (confirmed and tool in CONFIRM_ONLY_TOOLS):
        return
    raise ForbiddenToolError(f"Tool '{tool}' is not on the Wing Drop allowlist")


_PERSONAL_KEYS = {"addressline", "phonenumber", "phone", "mobile", "receivername", "username",
                  "email", "address", "latitude", "longitude", "lat", "lng"}
_PHONE = re.compile(r"(?<![\w])(?:\+?91[\s-]?)?[6-9]\d{9}(?![\w])")


def redact(value, key: str = ""):
    """Strip addresses, phone numbers and names before logging or recording."""
    k = key.lower().replace("_", "")
    if k == "addressid" and value:
        return "addr_••••" + str(value)[-3:]
    if k == "addressline":
        return "Demo address, Hostel 12"
    if k in _PERSONAL_KEYS:
        return None
    if isinstance(value, dict):
        return {kk: redact(v, kk) for kk, v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
    if isinstance(value, str) and k not in ("id", "menuitemid", "restaurantid", "groupid", "variationid"):
        return _PHONE.sub("[phone removed]", value)
    return value


class CallLog:
    def __init__(self, sink=None):
        self.entries: list[dict] = []
        self.sink = sink

    def add(self, mode: str, tool: str, args: dict, ok: bool, latency_ms: int, error: str | None = None):
        entry = {
            "id": len(self.entries) + 1,
            "ts": time.strftime("%H:%M:%S"),
            "mode": mode, "tool": tool,
            "args": json.dumps(redact(args), ensure_ascii=False),
            "ok": ok, "latency_ms": latency_ms,
            "error": redact(error) if error else None,
        }
        self.entries.append(entry)
        if self.sink:
            self.sink(entry)
        return entry
