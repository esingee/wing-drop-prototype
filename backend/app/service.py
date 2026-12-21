"""Orchestrates the simulation around the Swiggy adapter. One hostel, one live user."""
import asyncio
import random
import secrets
import time
from datetime import datetime, timedelta

from . import config
from .clock import DEMO_START, Clock
from .engine import batching, drop, economics, forecast, history, waivers
from .models import CartLine, MenuItem
from .store import Store
from .swiggy.adapter import SwiggyFood
from .swiggy.base import CallLog, SwiggyError
from .engine.util import seeded

HOSTEL = {"id": "H12", "name": "Hostel 12", "campus": "Demo Campus", "entrance_label": "H12 main entrance"}
NAMES = ["Aarav", "Diya", "Kabir", "Meera", "Rohan", "Sana", "Ishaan", "Nisha"]
PERSONAS = [{"id": "me", "name": "You", "is_live_user": True, "swiggy_one_student": True}] + [
    {"id": f"p{i}", "name": n, "is_live_user": False, "swiggy_one_student": i % 3 != 2} for i, n in enumerate(NAMES)]
RIDERS = ["Arjun", "Imran", "Suresh", "Vikram", "Manoj"]


class UserError(Exception):
    def __init__(self, message: str, status: int = 400, **extra):
        super().__init__(message)
        self.status, self.detail = status, {"message": message, **extra}


def iso(t: datetime) -> str:
    return t.isoformat(timespec="seconds")


def parse(s: str) -> datetime:
    return datetime.fromisoformat(s)


def line_key(line: CartLine):
    return (line.menu_item_id, tuple(sorted(s.choice_id for s in line.variants)),
            tuple(sorted(s.choice_id for s in line.addons)))


def price_line(item: MenuItem, line: CartLine) -> float:
    """Price for simulated (non-cart) orders, from the item's own menu data."""
    def chosen(groups, selections):
        picked = []
        for s in selections:
            choice = next((c for g in groups if g.group_id == s.group_id for c in g.choices if c.id == s.choice_id), None)
            if choice is None:
                raise UserError("That option is not on this item")
            picked.append((choice.price, s.quantity))
        return picked

    variants = chosen(item.variant_groups, line.variants)
    unit = item.price
    if variants:
        total = sum(p for p, _ in variants)
        unit = item.price + total if item.price_model == "additive" else (total or item.price)
    unit += sum(p * q for p, q in chosen(item.addon_groups, line.addons))
    return unit * line.quantity


class Service:
    def __init__(self, db_path=config.DB_PATH):
        self.store = Store(db_path)
        self.clock = Clock()
        self.log = CallLog(sink=self._on_log)
        self.log.entries = self.store.all("mcp_call_log")
        self.swiggy = SwiggyFood(self.log)
        self.assumptions = config.Assumptions()
        self.subscribers: set[asyncio.Queue] = set()
        self.lock = asyncio.Lock()
        self.cart_lock = asyncio.Lock()
        self.rng = random.Random(12)
        self.store.put("hostel", HOSTEL["id"], HOSTEL)
        for p in PERSONAS:
            self.store.put("persona", p["id"], p)
        hist = history.generate(HOSTEL["id"], DEMO_START)
        if not self.store.all("historical_order"):
            self.store.put("historical_order", "H12", [[iso(t), v] for t, v in hist])
        self.forecast = forecast.weekly_forecast(hist, DEMO_START)
        meta = self.store.get("meta", "state") or {}
        if meta:
            self.clock.jump_to(parse(meta["now"]))
            self.assumptions = config.Assumptions(**meta["assumptions"])
            self.swiggy.mode = meta["mode"]
        self.drop = meta.get("drop")
        self.orders: dict = {o["id"]: o for o in self.store.all("drop_order")}
        self.groups: dict = {g["code"]: g for g in self.store.all("friends_group")}
        self.batches: list = self.store.all("rider_batch")
        self.counter = meta.get("counter", 41)
        self.address_ids: dict = meta.get("address_ids", {})
        self.address_labels: dict = meta.get("address_labels", {})
        self.live_orders: list[datetime] = []
        self.cart_owner: tuple = (None, None)
        self.address_cache: dict = {}
        self.pending_friends: list = []
        self.last_slot = meta.get("last_slot") or self._slot(self.clock.now())
        self._clear_caches()

    # ---------- plumbing ----------
    def _clear_caches(self):
        self.menu_cache: dict = {}
        self.formats: dict[str, str] = {}  # menu_item_id -> variant format
        self.restaurant_cache = None

    def _on_log(self, entry):
        self.store.put("mcp_call_log", entry["id"], entry)
        self.publish("log")

    def publish(self, kind: str):
        for q in list(self.subscribers):
            q.put_nowait(kind)

    def save(self):
        self.store.put("meta", "state", {
            "now": iso(self.clock.now()), "assumptions": self.assumptions.dict(), "mode": self.swiggy.mode,
            "drop": self.drop, "counter": self.counter, "address_ids": self.address_ids,
            "address_labels": self.address_labels,
            "last_slot": self.last_slot})
        self.publish("state")

    # ---------- address and restaurants ----------
    async def addresses(self):
        cached = self.address_cache.get(self.swiggy.mode)
        if cached and time.monotonic() - cached[0] < 300:  # Swiggy asks for one fetch per session
            items, source = cached[1], cached[2]
        else:
            items, source = await self.swiggy.get_addresses()
            if source != "fallback":
                self.address_cache[self.swiggy.mode] = (time.monotonic(), items, source)
        labels = {a.id: a.label for a in items}
        if any(self.address_labels.get(k) != v for k, v in labels.items()):
            self.address_labels.update(labels)
            self.save()
        return {"addresses": [a.model_dump() for a in items], "selected": self.address_ids.get(self.swiggy.mode), "source": source}

    def select_address(self, address_id: str):
        previous = self.address_ids.get(self.swiggy.mode)
        if previous == address_id:
            return
        self.address_ids[self.swiggy.mode] = address_id
        if previous:  # restaurants differ by address
            self._clear_drop()
        self._clear_caches()
        self.save()

    async def address_id(self) -> str:
        chosen = self.address_ids.get(self.swiggy.mode)
        if chosen:
            return chosen
        if self.swiggy.mode == "fixture":
            items, _ = await self.swiggy.get_addresses()
            self.address_ids["fixture"] = items[0].id
            return items[0].id
        raise UserError("Pick your delivery address in the demo panel first", 409, need="address")

    async def restaurants(self):
        chosen = self.address_ids.get("live")
        if self.swiggy.mode == "live" and chosen and chosen not in self.address_labels:
            await self.addresses()  # so the header can name it
        if self.restaurant_cache is None:
            address = await self.address_id()
            found, sources = {}, set()
            for query in config.SEARCH_QUERIES:
                items, source = await self.swiggy.search_restaurants(address, query)
                sources.add(source)
                found.update({r.id: r for r in items})
            source = "fallback" if "fallback" in sources else sources.pop()
            if source == "fallback":  # try Swiggy again next time
                return list(found.values()), source
            self.restaurant_cache = (list(found.values()), source)
        return self.restaurant_cache

    async def menu(self, rid: str, page: int = 1):
        menu, source = await self.swiggy.get_restaurant_menu(rid, await self.address_id(), page)
        if page == 1:
            self.menu_cache[rid] = menu
        return menu, source

    async def cached_menu(self, rid: str):
        return self.menu_cache.get(rid) or (await self.menu(rid))[0]

    async def search(self, rid: str, query: str):
        items, source = await self.swiggy.search_menu(rid, query, await self.address_id())
        self.formats.update({i.id: i.variant_format for i in items if i.variant_format})
        return items, source

    def set_mode(self, mode: str):
        if mode == self.swiggy.mode:
            return
        self.swiggy.set_mode(mode)
        self._clear_drop()  # restaurant ids differ between modes
        self._clear_caches()
        self.save()

    def _clear_drop(self):
        self.drop, self.batches = None, []
        self.orders.clear(), self.groups.clear(), self.pending_friends.clear()
        self.store.clear("drop_", "drop_order", "friends_group", "rider_batch", "economics_snapshot")

    def delivery(self) -> dict:
        """What the student app shows at the top. Fixture mode keeps the demo hostel."""
        if self.swiggy.mode != "live":
            return {"address_id": None, "label": HOSTEL["entrance_label"]}
        chosen = self.address_ids.get("live")
        return {"address_id": chosen, "label": self.address_labels.get(chosen, "No address selected")}

    # ---------- drop lifecycle ----------
    @staticmethod
    def _slot(t: datetime) -> str:
        return t.strftime("%Y-%m-%d %H")

    def is_open(self) -> bool:
        return bool(self.drop and self.drop["status"] == "open" and self.clock.now() < parse(self.drop["closes_at"]))

    async def open_drop(self, trigger: str = "manual"):
        async with self.lock:
            if self.is_open():
                return self.drop
            if self.drop and self.drop["status"] == "open":
                self._close()
            found, source = await self.restaurants()
            now = self.clock.now()
            candidates = [drop.features(r, HOSTEL["id"], now.hour) for r in found]
            chosen = drop.choose(candidates, self.assumptions)
            if len(chosen) < 2:
                raise UserError("No drop: not enough nearby kitchens have spare capacity right now")
            number = len(self.store.all("drop_")) + 1
            self.drop = {
                "id": f"D{number}", "hostel_id": HOSTEL["id"], "status": "open", "trigger": trigger, "source": source,
                "opens_at": iso(now), "closes_at": iso(now + timedelta(minutes=self.assumptions.window_min)),
                "restaurants": chosen, "forecast_orders": round(self.forecast[(now.weekday(), now.hour)])}
            self.store.put("drop_", self.drop["id"], self.drop)
            self.last_slot = self._slot(now)
            self.save()
            return self.drop

    def close_drop(self):
        if not self.drop or self.drop["status"] != "open":
            raise UserError("No open drop to close", 409)
        self._close()

    def _close(self):
        closed_at = min(self.clock.now(), parse(self.drop["closes_at"]))
        self.drop.update(status="closed", closes_at=iso(closed_at))
        mine = [o for o in self.orders.values() if o["drop_id"] == self.drop["id"]]
        positions = {r["id"]: (r["x"], r["y"]) for r in self.drop["restaurants"]}
        a = self.assumptions
        for i, b in enumerate(batching.make_batches(mine, positions, a.rider_capacity, a.max_eta_delta_min)):
            members = [self.orders[x] for x in b["order_ids"]]
            # Food for the last order placed cannot be ready before its own prep time.
            arrive = max(parse(o["placed_at"]) for o in members) + timedelta(minutes=b["eta_min"])
            batch = {**b, "id": f"{self.drop['id']}-B{i + 1}", "drop_id": self.drop["id"],
                     "rider": RIDERS[i % len(RIDERS)], "arrive_at": iso(arrive)}
            self.batches.append(batch)
            self.store.put("rider_batch", batch["id"], batch)
            for o in members:
                o["batch_id"], o["arrive_at"] = batch["id"], iso(arrive)
                self.store.put("drop_order", o["id"], o)
        self.store.put("drop_", self.drop["id"], self.drop)
        self.save()

    async def tick(self):
        now = self.clock.now()
        if self.drop and self.drop["status"] == "open" and now >= parse(self.drop["closes_at"]):
            self._close()
        due = [p for p in self.pending_friends if p[0] <= time.monotonic()]
        for entry in due:
            self.pending_friends.remove(entry)
            await self._friend_orders(*entry[1:])
        slot = self._slot(now)
        recent = [t for t in self.live_orders if timedelta(0) <= now - t <= timedelta(minutes=15)]
        trigger = None
        if slot != self.last_slot:
            self.last_slot = slot
            if forecast.is_busy(self.forecast, now, self.assumptions.min_forecast_orders):
                trigger = "forecast"
        if len(recent) >= self.assumptions.live_threshold:
            trigger, self.live_orders = "live_threshold", []
        if trigger and not self.is_open():
            try:
                await self.open_drop(trigger)
            except (UserError, SwiggyError):
                pass  # e.g. no address picked yet; the panel can still open one by hand

    def set_clock(self, speed: int | None, jump_to: datetime | None):
        if speed:
            self.clock.set_speed(speed)
        if jump_to:
            if self.is_open() and not parse(self.drop["opens_at"]) <= jump_to < parse(self.drop["closes_at"]):
                self._close()
            self.clock.jump_to(jump_to)
            self.last_slot = None  # entering a slot by jumping can open a drop
        self.save()

    # ---------- cart (live user only) ----------
    def _drop_restaurant(self, rid: str | None):
        if not self.is_open():
            return None
        return next((r for r in self.drop["restaurants"] if r["id"] == rid), None)

    async def _read_cart(self, address: str):
        cart, source = await self.swiggy.get_cart(address)
        # Swiggy may omit the restaurant on a cart; fall back to the one we last added from.
        if cart.items and not cart.restaurant_id:
            cart.restaurant_id, cart.restaurant_name = self.cart_owner
        return cart, source

    async def cart(self):
        cart, source = await self._read_cart(await self.address_id())
        q = waivers.quote(cart.item_total, drop.features_minimum(cart.restaurant_id or ""), True,
                          self.assumptions, self._drop_restaurant(cart.restaurant_id) is not None)
        total = cart.item_total + cart.taxes_and_charges + q["delivery_fee"] + q["small_order_fee"] if cart.items else 0
        return {"cart": cart.model_dump(), "source": source, "quote": q, "pay_total": total,
                "over_cap": cart.to_pay > config.CART_CAP_INR, "cap": config.CART_CAP_INR}

    async def change_cart(self, rid: str, name: str | None, line: CartLine, delta: int, replace: bool, confirm_empty: bool = False):
        sample = not self.swiggy.fixture.is_recorded and rid in self.swiggy.fixture.data["get_restaurant_menu"]
        if self.swiggy.mode == "live" and sample and not config.HOSTED:
            raise UserError("This is a sample restaurant, so it cannot go in your real Swiggy cart", 409)
        async with self.cart_lock:
            address = await self.address_id()
            cart, _ = await self._read_cart(address)
            other = bool(cart.items) and cart.restaurant_id != rid
            if other and not replace:
                raise UserError(f"Your Swiggy cart already has items from {cart.restaurant_name or 'another restaurant'}.",
                                409, need="replace", current=cart.restaurant_name)
            lines = [] if other else [i.line.model_copy() for i in cart.items]
            # The cart response does not say which variant format an item uses.
            for existing in lines:
                if existing.variants:
                    existing.variant_format = self.formats.get(existing.menu_item_id) or line.variant_format
            match = next((x for x in lines if line_key(x) == line_key(line)), None)
            if match:
                match.quantity = max(0, min(20, match.quantity + delta))
            elif delta > 0:
                lines.append(line.model_copy(update={"quantity": delta}))
            else:
                return await self.cart()
            if self.swiggy.real_cart and not any(x.quantity > 0 for x in lines):
                # Swiggy cannot be emptied by an update, only by flush_food_cart, which needs a yes.
                if not confirm_empty:
                    raise UserError("Remove the last item? This empties your Swiggy cart.", 409, need="confirm_empty")
                await self.swiggy.flush_cart(confirmed=True)
            else:
                await self.swiggy.update_cart(rid, lines, address, name)
            self.cart_owner = (rid, name)
            self.publish("cart")
            return await self.cart()

    async def reset_cart(self):
        async with self.cart_lock:
            address = await self.address_id()
            cart, _ = await self._read_cart(address)
            if cart.items and self.swiggy.real_cart:
                await self.swiggy.flush_cart(confirmed=True)  # the panel asked "Empty your REAL Swiggy cart?" first
                cart, _ = await self.swiggy.get_cart(address)
            elif cart.items:
                lines = [i.line.model_copy(update={"quantity": 0}) for i in cart.items]
                await self.swiggy.update_cart(cart.restaurant_id or "", lines, address)
                cart, _ = await self.swiggy.get_cart(address)
            self.publish("cart")
            return {"empty": not cart.items}

    # ---------- orders ----------
    def _new_order(self, persona: dict, rid: str, rname: str, items: list, item_total: float,
                   taxes: float, group_code: str | None, is_live_cart: bool) -> dict:
        featured = self._drop_restaurant(rid)
        a = self.assumptions
        q = waivers.quote(item_total, featured["min_order_inr"] if featured else drop.features_minimum(rid),
                          persona["swiggy_one_student"], a, featured is not None)
        self.counter += 1
        order = {
            "id": f"WD-H12-{self.counter:04d}", "drop_id": self.drop["id"] if featured else None,
            "persona_id": persona["id"], "persona": persona["name"], "demo_friend": not persona["is_live_user"],
            "restaurant_id": rid, "restaurant_name": rname, "items": items, "item_total": item_total,
            "taxes": taxes, "quote": q, "total": item_total + taxes + q["delivery_fee"] + q["small_order_fee"],
            "solo_eta_min": featured["solo_eta_min"] if featured else 30, "payment_status": "simulated_paid",
            "placed_at": iso(self.clock.now()), "batch_id": None, "arrive_at": None,
            "group_code": group_code, "is_live_cart": is_live_cart}
        if not featured:
            order["arrive_at"] = iso(self.clock.now() + timedelta(minutes=order["solo_eta_min"]))
        self.orders[order["id"]] = order
        self.store.put("drop_order", order["id"], order)
        if featured:
            self.store.put("economics_snapshot", self.drop["id"], self.economics())
        self.save()
        return order

    async def pay(self, group_code: str | None, expect_drop: bool):
        async with self.cart_lock:
            state = await self.cart()
            cart = state["cart"]
            if not cart["items"]:
                raise UserError("Your cart is empty", 409)
            if expect_drop and not state["quote"]["in_drop"]:
                raise UserError("Drop closed. Check the new price.", 409, need="review")
            items = [{"name": i["name"], "quantity": i["line"]["quantity"], "total": i["total"]} for i in cart["items"]]
            group = self.groups.get(group_code or "")
            if not group or not self.drop or group["drop_id"] != self.drop["id"]:
                group_code = None
            order = self._new_order(PERSONAS[0], cart["restaurant_id"], cart["restaurant_name"] or "Restaurant",
                                    items, cart["item_total"], cart["taxes_and_charges"], group_code, True)
        # A live cart is left alone; only the in-memory fixture cart is emptied.
        if self.swiggy.mode == "fixture":
            self.swiggy.fixture.reset_cart()
        return order

    async def simulated_order(self, persona: dict, rid: str, lines: list[CartLine], group_code=None):
        featured = self._drop_restaurant(rid)
        if not featured:
            raise UserError("This drop has closed", 409)
        menu = await self.cached_menu(rid)
        catalog = {i.id: i for c in menu.categories for i in c.items}
        items, total = [], 0.0
        for line in lines:
            item = catalog.get(line.menu_item_id)
            if item is None:
                raise UserError("That item is not on the menu")
            if line.variants or line.addons:
                found, _ = await self.search(rid, item.name)
                item = next((i for i in found if i.id == item.id), item)
            price = price_line(item, line)
            total += price
            items.append({"name": item.name, "quantity": line.quantity, "total": price})
        if not items:
            raise UserError("Pick at least one item")
        return self._new_order(persona, rid, featured["name"], items, total, round(total * 0.05), group_code, False)

    async def random_order(self, persona=None, rid=None, group_code=None):
        """Weighted towards small orders (about Rs 80-250), matching the survey insight."""
        if not self.is_open():
            raise UserError("Open a drop first", 409)
        persona = persona or self.rng.choice(PERSONAS[1:])
        rid = rid or self.rng.choice(self.drop["restaurants"])["id"]
        menu = await self.cached_menu(rid)
        pool = [i for c in menu.categories for i in c.items if i.in_stock and i.price and not i.has_variants and not i.has_addons]
        if not pool:
            pool = [i for c in menu.categories for i in c.items if i.in_stock and i.price]
        if not pool:
            raise UserError("No orderable items on that menu")
        lines, total = [], 0
        cheap = [i for i in pool if 80 <= i.price <= 250] or pool
        for item in self.rng.sample(cheap, k=min(len(cheap), self.rng.choice([1, 1, 1, 2, 2, 3]))):
            if total and total + item.price > 250:
                break
            lines.append(CartLine(menu_item_id=item.id, quantity=1))
            total += item.price
        return await self.simulated_order(persona, rid, lines, group_code)

    def auto_fill(self, count: int):
        if not self.is_open():
            raise UserError("Open a drop first", 409)
        left_s = (parse(self.drop["closes_at"]) - self.clock.now()).total_seconds() / self.clock.speed
        gap = min(0.6, left_s * 0.8 / count)
        for i in range(count):
            self.pending_friends.append((time.monotonic() + gap * i, None, None, None))

    # ---------- friends ----------
    def create_group(self):
        if not self.is_open():
            raise UserError("Friends ordering opens with a drop", 409)
        existing = next((g for g in self.groups.values() if g["drop_id"] == self.drop["id"]), None)
        if existing:
            return existing
        code = secrets.token_hex(3).upper()
        group = {"code": code, "drop_id": self.drop["id"], "host_persona_id": "me", "created_at": iso(self.clock.now()),
                 "members": [{"persona_id": "me", "name": "You", "joined_via": "app", "demo_friend": False}]}
        self.groups[code] = group
        self.store.put("friends_group", code, group)
        self.save()
        return group

    def _group(self, code: str):
        group = self.groups.get(code)
        if not group:
            raise UserError("This invite link is no longer valid", 404)
        return group

    def group_view(self, code: str):
        group = self._group(code)
        members = []
        for m in group["members"]:
            mine = [o for o in self.orders.values() if o["persona_id"] == m["persona_id"] and o["drop_id"] == group["drop_id"]]
            members.append({**m, "status": "ordered" if mine else "deciding",
                            "restaurant": mine[-1]["restaurant_name"] if mine else None,
                            "amount": sum(o["total"] for o in mine), "order_id": mine[-1]["id"] if mine else None})
        current = bool(self.drop and self.drop["id"] == group["drop_id"])
        return {**group, "members": members, "open": current and self.is_open(),
                "closes_at": self.drop["closes_at"] if current else None}

    def join_group(self, code: str, phone: str, otp: str):
        group = self._group(code)
        digits = "".join(c for c in phone if c.isdigit())
        if len(digits) < 10:
            raise UserError("Enter a 10-digit phone number")
        if not (otp.isdigit() and 4 <= len(otp) <= 6):
            raise UserError("Enter any 4 to 6 digits (simulated OTP)")
        # The phone number is not stored; only its last two digits label the friend.
        persona = {"id": f"w{secrets.token_hex(3)}", "name": f"Friend ··{digits[-2:]}",
                   "is_live_user": False, "swiggy_one_student": False}
        self.store.put("persona", persona["id"], persona)
        group["members"].append({"persona_id": persona["id"], "name": persona["name"], "joined_via": "web", "demo_friend": False})
        self.store.put("friends_group", code, group)
        self.save()
        return persona

    def persona(self, pid: str) -> dict:
        p = self.store.get("persona", pid)
        if not p or p["is_live_user"]:
            raise UserError("Unknown friend; join again", 404)
        return p

    def friends_join(self, code: str | None, count: int):
        group = self._group(code) if code else self.create_group()
        if not self.is_open() or group["drop_id"] != self.drop["id"]:
            raise UserError("That group's drop has closed", 409)
        taken = {m["persona_id"] for m in group["members"]}
        free = [p for p in PERSONAS[1:] if p["id"] not in taken][:count]
        used = {o["restaurant_id"] for o in self.orders.values() if o["group_code"] == group["code"]}
        order_of = sorted(self.drop["restaurants"], key=lambda r: r["id"] in used)
        for i, p in enumerate(free):
            group["members"].append({"persona_id": p["id"], "name": p["name"], "joined_via": "web" if i % 2 else "app", "demo_friend": True})
            self.pending_friends.append((time.monotonic() + 2 * (i + 1), p, order_of[i % len(order_of)]["id"], group["code"]))
        self.store.put("friends_group", group["code"], group)
        self.save()
        return group

    async def _friend_orders(self, persona, rid, code):
        try:
            await self.random_order(persona, rid, code)
        except (UserError, SwiggyError):
            pass  # drop closed before this friend decided

    # ---------- views ----------
    def economics(self):
        fees = [o["quote"]["small_order_fee_waived"] for o in self.orders.values()
                if self.drop and o["drop_id"] == self.drop["id"]]
        a = self.assumptions
        return economics.snapshot(a.c_solo_trip, a.b_batch_trip, fees, a.rider_capacity)

    def _names(self, drop_id: str | None) -> dict:
        saved = self.store.get("drop_", drop_id) if drop_id else None
        return {r["id"]: r["name"] for r in saved["restaurants"]} if saved else {}

    def _batch_views(self) -> list:
        """Batches of the most recently dispatched drop, even after the next one has opened."""
        if not self.batches:
            return []
        drop_id = self.batches[-1]["drop_id"]
        names = self._names(drop_id)
        out = []
        for b in (x for x in self.batches if x["drop_id"] == drop_id):
            members = [self.orders[x] for x in b["order_ids"]]
            waits = [(parse(b["arrive_at"]) - parse(o["placed_at"])).total_seconds() / 60 - o["solo_eta_min"] for o in members]
            out.append({**b, "route_names": [names.get(r, "?") for r in b["route"]],
                        "friends": sum(1 for o in members if o["group_code"]),
                        "max_extra_wait_min": round(max(0, max(waits)), 1)})
        return out

    def order_view(self, order_id: str):
        o = self.orders.get(order_id)
        if not o:
            raise UserError("Order not found", 404)
        now = self.clock.now()
        batch = next((b for b in self.batches if b["id"] == o["batch_id"]), None)
        waiting = o["drop_id"] is not None and not o["arrive_at"]
        arrive = parse(o["arrive_at"]) if o["arrive_at"] else None
        if waiting:
            step = 1
        elif now >= arrive:
            step = 4
        elif now >= arrive - timedelta(minutes=3):
            step = 3
        elif now >= arrive - timedelta(minutes=batching.LAST_LEG_MIN + 3):
            step = 2
        else:
            step = 1
        names = self._names(o["drop_id"])
        in_drop = [x for x in self.orders.values() if o["drop_id"] and x["drop_id"] == o["drop_id"]]
        return {**o, "step": step, "waiting_for_window": waiting,
                "closes_at": self.drop["closes_at"] if waiting and self.drop else None,
                "others": max(0, len(in_drop) - 1),
                "rider": batch and {"name": batch["rider"], "carrying": len(batch["order_ids"]),
                                    "route": [names.get(r, "Restaurant") for r in batch["route"]] + [HOSTEL["entrance_label"]],
                                    "eta_min": batch["eta_min"]}}

    def savings(self):
        now = self.clock.now()
        done = [o for o in self.orders.values() if o["persona_id"] == "me" and o["drop_id"]
                and o["arrive_at"] and parse(o["arrive_at"]) <= now and o["placed_at"][:7] == iso(now)[:7]]
        return {"saved": sum(o["quote"]["savings"] for o in done), "drops": len({o["drop_id"] for o in done})}

    def state(self):
        now = self.clock.now()
        d = self.drop
        view = None
        if d:
            mine = [o for o in self.orders.values() if o["drop_id"] == d["id"]]
            status = d["status"]
            if status == "closed":
                if not mine:
                    status = "cancelled"
                elif all(parse(o["arrive_at"]) <= now for o in mine):
                    status = "delivered"
                else:
                    status = "dispatched"
            fees = sum(o["quote"]["savings"] for o in mine)
            econ = self.economics()
            thin = status != "open" and mine and not econ["passes"]
            view = {**d, "status": status, "joined": len(mine), "orders": mine[::-1],
                    "fees_waived": fees, "economics": econ,
                    "absorbed": round(max(0, fees - max(0, econ["saving_per_order"] or 0) * len(mine))) if thin else 0}
        my_orders = [o["id"] for o in self.orders.values() if o["persona_id"] == "me"]
        return {
            "now": iso(now), "speed": self.clock.speed, "hostel": HOSTEL, "delivery": self.delivery(), "drop": view, "batches": self._batch_views(),
            "forecast": forecast.next_24h(self.forecast, now.replace(hour=0, minute=0, second=0, microsecond=0),
                                          self.assumptions.min_forecast_orders),
            "assumptions": self.assumptions.dict(), "economics_idle": self.economics(),
            "swiggy": self.swiggy.status(), "savings": self.savings(),
            "my_order_id": my_orders[-1] if my_orders else None,
            "group_code": next((g["code"] for g in self.groups.values() if d and g["drop_id"] == d["id"]), None),
        }

    def reset(self):
        """Clears prototype state. Never touches a live Swiggy cart."""
        self.drop, self.batches, self.counter = None, [], 41
        self.orders.clear(), self.groups.clear(), self.pending_friends.clear()
        self.live_orders = []
        self.store.clear("drop_", "drop_order", "friends_group", "rider_batch", "economics_snapshot", "mcp_call_log")
        self.log.entries = []
        self.clock = Clock()
        self.assumptions = config.Assumptions()
        self.rng = random.Random(12)
        self.last_slot = self._slot(self.clock.now())
        self.swiggy.fixture.reset_cart()
        self._clear_caches()
        self.save()
