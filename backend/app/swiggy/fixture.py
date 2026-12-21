"""Replays recorded (or hand-written sample) responses. Cart lives in memory."""
import json
import os

from .. import config
from .base import SwiggyError


class FixtureBackend:
    def __init__(self, directory=None):
        directory = directory or config.FIXTURES_DIR
        recorded = directory / "recorded.json"
        use_recorded = recorded.exists() and not config.HOSTED and os.getenv("WINGDROP_FIXTURE_SET") != "sample"  # tests pin the sample set
        self.path = recorded if use_recorded else directory / "sample.json"
        self.data = json.loads(self.path.read_text())
        self.is_recorded = use_recorded
        self.reset_cart()

    def reset_cart(self):
        self.cart_restaurant: str | None = None
        self.cart_lines: dict[tuple, dict] = {}

    def call(self, tool: str, args: dict) -> dict:
        d = self.data
        if tool == "get_addresses":
            return d["get_addresses"]
        if tool == "search_restaurants":
            by_query = d["search_restaurants"]
            return by_query.get(args["query"], {"restaurants": [], "query": args["query"]})
        if tool == "get_restaurant_menu":
            menu = d["get_restaurant_menu"].get(args["restaurantId"])
            if menu is None:
                raise SwiggyError("No recorded menu for this restaurant")
            return menu
        if tool == "search_menu":
            rid = args.get("restaurantIdOfAddedItem")
            q = args["query"].lower()
            items = [i for i in self._all_items(rid) if q in i["name"].lower()]
            return {"items": items, "query": args["query"], "totalItems": len(items), "hasMore": False}
        if tool == "update_food_cart":
            return self._update(args)
        if tool == "get_food_cart":
            return self._cart()
        if tool == "get_payment_options":
            return d.get("get_payment_options", {"allMethods": []})
        if tool == "flush_food_cart":
            self.reset_cart()
            return {"success": True}
        if tool == "fetch_food_coupons":
            return {"coupon_sections": []}
        raise SwiggyError(f"No fixture for {tool}")

    def _all_items(self, rid: str | None) -> list[dict]:
        """search_menu shaped items: detailed entries win over browse entries."""
        out = []
        for key, menu in self.data["get_restaurant_menu"].items():
            if rid and key != rid:
                continue
            detail = {i["menu_item_id"]: i for i in self.data.get("search_menu", {}).get(key, [])}
            for cat in menu["categories"]:
                for sub in cat.get("subcategories") or [cat]:
                    for i in sub.get("items", []):
                        out.append(detail.get(i["id"]) or {
                            "menu_item_id": i["id"], "name": i["name"], "price": i.get("price"),
                            "isVeg": i.get("isVeg"), "inStock": i.get("inStock", 1), "restaurant_id": key})
        return out

    def _update(self, args: dict) -> dict:
        rid = args["restaurantId"]
        if rid != self.cart_restaurant:
            self.cart_lines, self.cart_restaurant = {}, rid
        for line in args["cartItems"]:
            key = (line["menu_item_id"], json.dumps([line.get("variants"), line.get("variantsV2"), line.get("addons")]))
            if line["quantity"] <= 0:
                self.cart_lines.pop(key, None)
            else:
                self.cart_lines[key] = line
        if not self.cart_lines:
            self.cart_restaurant = None
        return self._cart()

    def _cart(self) -> dict:
        if not self.cart_lines:
            return {"data": {"items": [], "pricing": {"item_total": 0, "delivery_charge": 0, "taxes_and_charges": 0, "to_pay": 0}}}
        rid = self.cart_restaurant
        catalog = {i["menu_item_id"]: i for i in self._all_items(rid)}
        items, total = [], 0.0
        for line in self.cart_lines.values():
            item = catalog.get(line["menu_item_id"])
            if item is None:
                raise SwiggyError("Unknown menu item")
            chosen = line.get("variants") or line.get("variantsV2") or []
            variations = list(item.get("variations") or [])
            for g in item.get("variantsV2") or []:
                variations += g["variations"]
            prices = [v.get("price", 0) for s in chosen for v in variations if v["id"] == s["variation_id"]]
            unit = item.get("price") or 0
            if prices:
                unit = unit + sum(prices) if item.get("priceModel") == "additive" else sum(prices)
            for a in line.get("addons") or []:
                unit += next((c["price"] for g in item.get("addons", []) for c in g["choices"]
                              if c["id"] == a["choice_id"]), 0) * a.get("quantity", 1)
            price = unit * line["quantity"]
            total += price
            items.append({"menu_item_id": item["menu_item_id"], "name": item["name"], "quantity": line["quantity"],
                          "subtotal": price, "total": price, "final_price": price,
                          "variants": chosen, "addons": line.get("addons") or []})
        taxes = round(total * 0.05)
        delivery = 35
        name = self.data["get_restaurant_menu"][rid]["restaurant"]["name"]
        return {"data": {"restaurant": {"id": rid, "name": name}, "items": items, "item_count": len(items),
                         "pricing": {"item_total": total, "delivery_charge": delivery,
                                     "taxes_and_charges": taxes, "to_pay": total + delivery + taxes}}}
