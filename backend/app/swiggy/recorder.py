"""`make fixtures`: run read-only calls once in live mode, save redacted raw responses."""
import asyncio
import json
import sys

from .. import config
from . import mapping
from .base import check_allowed, redact
from .live import LiveBackend

READ_ONLY = {"get_addresses", "search_restaurants", "get_restaurant_menu", "search_menu", "get_payment_options"}


async def record(address_id: str | None, live=None, directory=None):
    live = live or LiveBackend()

    async def call(tool, args):
        assert tool in READ_ONLY
        check_allowed(tool)
        print("  ", tool, args.get("query") or args.get("restaurantId") or "")
        return await live.call(tool, args)

    addresses = await call("get_addresses", {})
    if not address_id:
        for a in mapping.addresses(addresses):
            print(f"{a.id}\t{a.label}")
        sys.exit("Re-run with: make fixtures ADDRESS_ID=<id>")
    # Tags and IDs of saved addresses can be personal, so the file gets a stand-in.
    out = {"get_addresses": {"addresses": [{"id": "addr_recorded", "addressTag": "Hostel 12",
                                            "addressLine": "Demo address, Hostel 12"}]},
           "search_restaurants": {}, "get_restaurant_menu": {}, "search_menu": {}}
    if not any(str(a["id"]) == address_id for a in addresses["addresses"]):
        sys.exit("That address id is not on the first page of your saved addresses")
    found = {}
    for q in config.SEARCH_QUERIES:
        data = await call("search_restaurants", {"addressId": address_id, "query": q})
        out["search_restaurants"][q] = data
        found.update({r.id: r for r in mapping.restaurants(data)})
    for rid in list(found)[:8]:
        menu = await call("get_restaurant_menu", {"addressId": address_id, "restaurantId": rid, "pageSize": 8})
        out["get_restaurant_menu"][rid] = {**menu, "hasMore": False}  # one page is saved
        custom = [i for c in mapping.menu(menu).categories for i in c.items if i.has_variants or i.has_addons]
        details = []
        for item in custom[:2]:
            try:
                data = await call("search_menu", {"addressId": address_id, "query": item.name, "restaurantIdOfAddedItem": rid})
            except Exception as exc:  # one odd item should not lose the whole recording
                print("   skipped item:", str(exc)[:100])
                continue
            details += [i for i in data.get("items", []) if str(i.get("menu_item_id")) == item.id]
        out["search_menu"][rid] = details
    try:
        out["get_payment_options"] = await call("get_payment_options", {"addressId": address_id})
    except Exception as exc:  # optional; needs a non-empty cart on some accounts
        print("   payment options skipped:", exc)
    saved = out["get_restaurant_menu"]
    for data in out["search_restaurants"].values():
        data["restaurants"] = [r for r in data.get("restaurants", []) if str(r.get("id")) in saved]
    path = (directory or config.FIXTURES_DIR) / "recorded.json"
    path.write_text(json.dumps(redact(out), indent=1, ensure_ascii=False))
    print("Saved", path, "- read it before committing: redaction is by field name.")


async def main(address_id):
    live = LiveBackend()
    try:
        await record(address_id, live=live)
    finally:
        await live.close()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] else None))
