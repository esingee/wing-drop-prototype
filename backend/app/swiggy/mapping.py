"""Raw Swiggy `data` payloads (documented shapes) -> models. Used for live AND fixture data."""
from ..models import (Address, Cart, CartItem, CartLine, Choice, Menu, MenuCategory, MenuItem,
                      OptionGroup, PaymentOption, Restaurant, Selection)


def address(raw: dict) -> Address:
    tag = raw.get("addressTag") or raw.get("addressCategory") or "Saved address"
    parts = [p.strip() for p in (raw.get("addressLine") or "").split(",") if p.strip()]
    # Keep only area and city so the user can tell addresses apart without exposing the line.
    area = ", ".join(p for p in parts[-3:] if not any(c.isdigit() for c in p))
    return Address(id=str(raw["id"]), label=f"{tag} · {area}" if area else tag)


def addresses(data: dict) -> list[Address]:
    return [address(a) for a in data.get("addresses", [])]


def restaurants(data: dict) -> list[Restaurant]:
    out = []
    for r in data.get("restaurants", []):
        if not r.get("id") or r.get("availabilityStatus", "OPEN") != "OPEN":
            continue
        out.append(Restaurant(
            id=str(r["id"]), name=r["name"], cuisines=r.get("cuisines") or [],
            avg_rating=r.get("avgRating"), delivery_time_min=r.get("deliveryTimeMinutes"),
            distance_km=r.get("distanceKm"), area=r.get("areaName"), image_url=r.get("imageUrl")))
    return out


def _browse_item(i: dict) -> MenuItem:
    return MenuItem(
        id=str(i["id"]), name=i["name"], price=i.get("price") or 0, description=i.get("description"),
        is_veg=i.get("isVeg"), in_stock=bool(i.get("inStock", 1)), image_url=i.get("imageUrl"),
        is_bestseller=bool(i.get("isBestseller")),
        has_variants=bool(i.get("hasVariants")), has_addons=bool(i.get("hasAddons")))


def menu(data: dict) -> Menu:
    info = data.get("restaurant") or {}
    cats = []
    for c in data.get("categories", []):
        for sub in c.get("subcategories") or [c]:
            title = c["title"] if sub is c else f"{c['title']} · {sub['title']}"
            items = [_browse_item(i) for i in sub.get("items", [])]
            if items:
                cats.append(MenuCategory(title=title, items=items))
    return Menu(restaurant_id=str(info.get("id", "")), restaurant_name=info.get("name", ""),
                rating=info.get("avgRating"), total_ratings=info.get("totalRatingsString"),
                cost_for_two=info.get("costForTwoMessage"), cuisines=info.get("cuisines") or [],
                area=info.get("areaName"), delivery_time_min=info.get("deliveryTime"),
                categories=cats, page=data.get("page", 1), has_more=bool(data.get("hasMore")))


def _choice(c: dict) -> Choice:
    return Choice(id=str(c["id"]), name=c.get("name") or "Option", price=c.get("price") or 0,
                  default=bool(c.get("default")), in_stock=bool(c.get("inStock", 1)),
                  depends_on=c.get("dependsOn"))


def search_item(i: dict) -> MenuItem:
    item = MenuItem(
        id=str(i["menu_item_id"]), name=i["name"], price=i.get("price") or 0,
        is_veg=i.get("isVeg"), in_stock=bool(i.get("inStock", 1)), image_url=i.get("imageUrl"),
        is_bestseller=bool(i.get("isBestseller")), price_model=i.get("priceModel"))
    if i.get("variantsV2"):
        item.variant_format = "variantsV2"
        item.variant_groups = [
            OptionGroup(group_id=str(g["groupId"]), name=g.get("name", "Choose"), min=1, max=1,
                        choices=[_choice(v) for v in g["variations"]])
            for g in i["variantsV2"]]
    elif i.get("variations"):
        item.variant_format = "variations"
        groups: dict[str, list] = {}
        for v in i["variations"]:
            if v.get("id") and v.get("groupId"):
                groups.setdefault(str(v["groupId"]), []).append(_choice(v))
        item.variant_groups = [OptionGroup(group_id=g, name="Choose one", min=1, max=1, choices=c)
                               for g, c in groups.items()]
    item.addon_groups = [
        OptionGroup(group_id=str(g["groupId"]), name=g.get("groupName", "Add-ons"),
                    min=max(g.get("minAddons") or 0, 0), max=g.get("maxAddons") if (g.get("maxAddons") or 0) > 0 else len(g["choices"]),
                    choices=[_choice(c) for c in g["choices"]])
        for g in i.get("addons") or []]
    item.has_variants, item.has_addons = bool(item.variant_groups), bool(item.addon_groups)
    return item


def search_items(data: dict, restaurant_id: str) -> list[MenuItem]:
    return [search_item(i) for i in data.get("items", [])
            if i.get("menu_item_id") and str(i.get("restaurant_id") or restaurant_id) == restaurant_id]


def _selections(raw: list | None, id_keys: tuple) -> list[Selection]:
    out = []
    for s in raw or []:
        group = s.get("group_id") or s.get("groupId")
        choice = next((s[k] for k in id_keys if s.get(k)), None)
        if group and choice:
            out.append(Selection(group_id=str(group), choice_id=str(choice), quantity=s.get("quantity") or 1))
    return out


def cart(data: dict) -> Cart:
    body = data.get("data") or data  # tolerate one level less nesting
    rest = body.get("restaurant") or {}
    pricing = body.get("pricing") or {}
    def paid(i):
        return next((i[k] for k in ("final_price", "total", "subtotal") if i.get(k) is not None), 0)

    def before_offer(i):
        was = max((i.get(k) or 0 for k in ("subtotal", "total")), default=0)
        return was if was > paid(i) else None

    items = [
        CartItem(
            name=i["name"], total=paid(i), original=before_offer(i),
            line=CartLine(menu_item_id=str(i["menu_item_id"]), quantity=i["quantity"],
                          variants=_selections(i.get("variants"), ("variation_id", "variationId", "id")),
                          addons=_selections(i.get("addons"), ("choice_id", "id"))))
        for i in body.get("items") or [] if i.get("quantity")]
    return Cart(
        restaurant_id=str(rest["id"]) if rest.get("id") else None, restaurant_name=rest.get("name"),
        items=items, item_total=pricing.get("item_total", 0), delivery_charge=pricing.get("delivery_charge", 0),
        taxes_and_charges=pricing.get("taxes_and_charges", 0), to_pay=pricing.get("to_pay", 0),
        issue=body.get("modifier_issue"))


def cart_line_args(line: CartLine) -> dict:
    """The one place cartItems are built. Only {menu_item_id, quantity} is documented;
    the variant/add-on field names must be checked against the live tools/list schema."""
    out: dict = {"menu_item_id": line.menu_item_id, "quantity": line.quantity}
    if line.variants:
        out[line.variant_format or "variants"] = [
            {"group_id": s.group_id, "variation_id": s.choice_id} for s in line.variants]
        if line.variant_format == "variations":
            out["variants"] = out.pop("variations")
    if line.addons:
        out["addons"] = [{"group_id": s.group_id, "choice_id": s.choice_id} for s in line.addons]
    return out


def payment_options(data: dict) -> list[PaymentOption]:
    return [PaymentOption(id=str(m["id"]), name=m.get("displayName") or str(m["id"]))
            for m in data.get("allMethods", []) if m.get("enabled", True)]
