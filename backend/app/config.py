"""Env vars and ILLUSTRATIVE engine defaults (Swiggy-internal numbers are assumptions)."""
import os
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = ROOT / "fixtures"
SECRETS_DIR = ROOT / ".secrets"
DB_PATH = Path(os.getenv("WINGDROP_DB", ROOT / "wingdrop.db"))

MCP_URL = os.getenv("SWIGGY_MCP_URL", "https://mcp.swiggy.com/food")
# Public build: visitors may sign in to their own Swiggy account (read-only; tokens stay in memory).
HOSTED_SIGNIN = os.getenv("WINGDROP_HOSTED_SIGNIN") == "1"
_public = os.getenv("WINGDROP_PUBLIC_URL") or os.getenv("RENDER_EXTERNAL_URL", "")
REDIRECT_URI = os.getenv("SWIGGY_REDIRECT_URI", f"{_public.rstrip('/')}/auth/callback" if _public else "http://localhost:8000/auth/callback")
FRONTEND_URL = os.getenv("FRONTEND_URL", _public.rstrip("/") if os.getenv("WINGDROP_HOSTED") == "1" else "http://localhost:5173")
# Public build: sample data only, no Swiggy sign-in, no live calls, one private room per visitor.
HOSTED = os.getenv("WINGDROP_HOSTED") == "1"
MAX_ROOMS = int(os.getenv("WINGDROP_MAX_ROOMS", "150"))
ROOM_IDLE_S = 3 * 3600
DEFAULT_MODE = "fixture" if HOSTED else os.getenv("SWIGGY_MODE", "fixture")
LIVE_TIMEOUT_S = 8.0

SEARCH_QUERIES = ("biryani", "rolls", "pizza")  # search_restaurants requires a query
CART_CAP_INR = 1000


@dataclass
class Assumptions:
    """Every value here is illustrative and editable in the demo panel."""
    c_solo_trip: float = 55
    b_batch_trip: float = 90
    small_order_fee: float = 25
    small_order_threshold: float = 149
    reduced_delivery_fee: float = 15
    window_min: int = 10
    rider_capacity: int = 6
    min_forecast_orders: float = 8
    live_threshold: int = 6
    max_route_km: float = 1.5
    max_kitchen_load: int = 80
    max_eta_delta_min: float = 3

    def dict(self):
        return asdict(self)
