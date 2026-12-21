from pydantic import BaseModel, Field


class Address(BaseModel):
    """Only a short label ever leaves the backend: no phone number, no full address line."""
    id: str
    label: str


class Restaurant(BaseModel):
    id: str
    name: str
    cuisines: list[str] = []
    avg_rating: float | None = None
    delivery_time_min: int | None = None
    distance_km: float | None = None
    area: str | None = None
    image_url: str | None = None


class Choice(BaseModel):
    id: str
    name: str
    price: float = 0
    default: bool = False
    in_stock: bool = True
    depends_on: dict | None = None


class OptionGroup(BaseModel):
    group_id: str
    name: str
    min: int = 0
    max: int = 1
    choices: list[Choice]


class MenuItem(BaseModel):
    id: str
    name: str
    price: float = 0
    description: str | None = None
    is_veg: bool | None = None
    image_url: str | None = None
    is_bestseller: bool = False
    in_stock: bool = True
    has_variants: bool = False
    has_addons: bool = False
    variant_format: str | None = None  # "variations" | "variantsV2"
    price_model: str | None = None  # "additive" | "combination"
    variant_groups: list[OptionGroup] = []
    addon_groups: list[OptionGroup] = []


class MenuCategory(BaseModel):
    title: str
    items: list[MenuItem]


class Menu(BaseModel):
    restaurant_id: str
    restaurant_name: str
    rating: float | None = None
    total_ratings: str | None = None
    cost_for_two: str | None = None
    cuisines: list[str] = []
    area: str | None = None
    delivery_time_min: int | None = None
    categories: list[MenuCategory]
    page: int = 1
    has_more: bool = False


class Selection(BaseModel):
    group_id: str
    choice_id: str
    quantity: int = 1


class CartLine(BaseModel):
    menu_item_id: str
    quantity: int = Field(ge=0, le=20)
    variant_format: str | None = None
    variants: list[Selection] = []
    addons: list[Selection] = []


class CartItem(BaseModel):
    line: CartLine
    name: str
    total: float
    original: float | None = None  # before a Swiggy item offer, when one applies


class Cart(BaseModel):
    restaurant_id: str | None = None
    restaurant_name: str | None = None
    items: list[CartItem] = []
    item_total: float = 0
    delivery_charge: float = 0
    taxes_and_charges: float = 0
    to_pay: float = 0
    issue: str | None = None


class PaymentOption(BaseModel):
    id: str
    name: str
