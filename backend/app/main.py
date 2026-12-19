"""Wing Drop API. Swiggy is called only through app.swiggy.adapter."""
import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import config
from .clock import DEMO_START
from .models import CartLine
from .service import Service, UserError
from .swiggy import oauth
from .swiggy.base import ForbiddenToolError, SwiggyError

svc: Service = None  # set in lifespan
log = logging.getLogger("wingdrop")


@asynccontextmanager
async def lifespan(_: FastAPI):
    global svc
    svc = Service(config.DB_PATH)

    async def ticker():
        while True:
            try:
                await svc.tick()
            except Exception:
                log.exception("tick failed")
            await asyncio.sleep(0.5)

    task = asyncio.create_task(ticker())
    yield
    task.cancel()
    svc.save()


app = FastAPI(title="Wing Drop prototype", lifespan=lifespan)


@app.middleware("http")
async def local_only(request: Request, call_next):
    """This server can edit a real cart: refuse requests made on behalf of other websites."""
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD") and origin and origin.split("//")[-1].split(":")[0] not in ("localhost", "127.0.0.1"):
        return JSONResponse({"message": "Cross-origin request refused"}, 403)
    if request.url.hostname not in ("localhost", "127.0.0.1", "testserver"):
        return JSONResponse({"message": "Local access only"}, 403)
    return await call_next(request)


@app.exception_handler(UserError)
async def user_error(_, exc: UserError):
    return JSONResponse(exc.detail, exc.status)


@app.exception_handler(SwiggyError)
async def swiggy_error(_, exc: SwiggyError):
    return JSONResponse({"message": str(exc)}, 502)


@app.exception_handler(ForbiddenToolError)
async def forbidden(_, exc):
    return JSONResponse({"message": str(exc)}, 403)


class Mode(BaseModel):
    mode: str = Field(pattern="^(live|fixture)$")


class AddressPick(BaseModel):
    address_id: str


class CartChange(BaseModel):
    restaurant_id: str
    restaurant_name: str | None = None
    line: CartLine
    delta: int = Field(ge=-20, le=20)
    replace: bool = False


class Pay(BaseModel):
    group_code: str | None = None
    expect_drop: bool = False


class Join(BaseModel):
    phone: str
    otp: str


class FriendOrder(BaseModel):
    persona_id: str
    restaurant_id: str
    items: list[CartLine]


class ClockChange(BaseModel):
    speed: int | None = Field(default=None)
    jump_to: datetime | None = None
    demo_start: bool = False


class Count(BaseModel):
    count: int = Field(default=1, ge=1, le=30)
    group_code: str | None = None


class AssumptionChange(BaseModel):
    c_solo_trip: float | None = Field(default=None, ge=0, le=1000)
    b_batch_trip: float | None = Field(default=None, ge=0, le=1000)
    small_order_fee: float | None = Field(default=None, ge=0, le=500)
    small_order_threshold: float | None = Field(default=None, ge=0, le=2000)
    reduced_delivery_fee: float | None = Field(default=None, ge=0, le=500)


def src(items, source):
    return {"items": [i.model_dump() for i in items], "source": source}


@app.get("/api/health")
async def health():
    return {"ok": True}


@app.get("/api/state")
async def state():
    return svc.state()


@app.get("/api/auth/status")
async def auth_status():
    return svc.swiggy.status()


@app.get("/api/auth/login")
async def login():
    return RedirectResponse(await oauth.authorize_url())


@app.get("/auth/callback")
async def callback(code: str = "", state: str = "", error: str = ""):
    result = "failed"
    if code and not error:
        try:
            await oauth.exchange(code, state)
            result = "ok"
            await svc.swiggy.live.save_tool_schemas()
        except Exception:
            log.exception("sign-in step failed")
    return RedirectResponse(f"{config.FRONTEND_URL}/demo?signin={result}")


@app.post("/api/auth/logout")
async def logout():
    oauth.sign_out()
    svc.save()
    return {"ok": True}


@app.post("/api/mode")
async def mode(body: Mode):
    svc.set_mode(body.mode)
    return svc.swiggy.status()


@app.get("/api/addresses")
async def addresses():
    return await svc.addresses()


@app.post("/api/addresses/select")
async def select_address(body: AddressPick):
    svc.select_address(body.address_id)
    return {"ok": True}


@app.get("/api/restaurants")
async def restaurants():
    return src(*await svc.restaurants())


@app.get("/api/restaurants/{rid}/menu")
async def menu(rid: str, page: int = 1):
    m, source = await svc.menu(rid, page)
    return {**m.model_dump(), "source": source}


@app.get("/api/restaurants/{rid}/search")
async def search(rid: str, q: str):
    if not q.strip():
        return {"items": [], "source": svc.swiggy.mode}
    return src(*await svc.search(rid, q.strip()))


@app.get("/api/cart")
async def cart():
    return await svc.cart()


@app.post("/api/cart/items")
async def cart_items(body: CartChange):
    return await svc.change_cart(body.restaurant_id, body.restaurant_name, body.line, body.delta, body.replace)


@app.get("/api/payment-options")
async def payment_options():
    try:
        options, source = await svc.swiggy.get_payment_options(await svc.address_id())
    except SwiggyError:
        options, source = [], "unavailable"
    return src(options, source)


@app.post("/api/orders")
async def pay(body: Pay):
    return await svc.pay(body.group_code, body.expect_drop)


@app.get("/api/orders/{order_id}")
async def order(order_id: str):
    return svc.order_view(order_id)


@app.post("/api/drops/open")
async def open_drop():
    return await svc.open_drop("manual")


@app.post("/api/drops/close")
async def close_drop():
    svc.close_drop()
    return {"ok": True}


@app.post("/api/groups")
async def create_group():
    return svc.create_group()


@app.get("/api/groups/{code}")
async def group(code: str):
    return svc.group_view(code)


@app.post("/api/groups/{code}/join")
async def join(code: str, body: Join):
    return svc.join_group(code, body.phone, body.otp)


@app.post("/api/groups/{code}/orders")
async def friend_order(code: str, body: FriendOrder):
    group = svc.group_view(code)
    if not group["open"] or body.persona_id not in [m["persona_id"] for m in group["members"]]:
        raise UserError("This group's drop has closed, or you have not joined it", 409)
    return await svc.simulated_order(svc.persona(body.persona_id), body.restaurant_id, body.items, code)


@app.get("/api/ops/mcp-log")
async def mcp_log(since: int = 0):
    return svc.log.entries[since:]


@app.get("/api/events")
async def events(request: Request):
    queue: asyncio.Queue = asyncio.Queue()
    svc.subscribers.add(queue)

    async def stream():
        try:
            yield "retry: 1000\n\n"
            while not await request.is_disconnected():
                try:
                    yield f"data: {await asyncio.wait_for(queue.get(), 10)}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        finally:
            svc.subscribers.discard(queue)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@app.post("/api/demo/clock")
async def set_clock(body: ClockChange):
    if body.speed is not None and body.speed not in (1, 10, 60):
        raise UserError("Speed must be 1, 10 or 60")
    svc.set_clock(body.speed, DEMO_START if body.demo_start else body.jump_to)
    return {"ok": True}


@app.post("/api/demo/simulate-order")
async def simulate(body: Count):
    """One order now, or `count` orders arriving one after another within the window."""
    if body.count == 1:
        await svc.random_order()
    else:
        svc.auto_fill(body.count)
    return {"added": body.count}


@app.post("/api/demo/live-surge")
async def surge():
    svc.live_orders += [svc.clock.now()] * svc.assumptions.live_threshold
    return {"ok": True}


@app.post("/api/demo/friends-join")
async def friends_join(body: Count):
    return svc.friends_join(body.group_code, body.count)


@app.post("/api/demo/assumptions")
async def assumptions(body: AssumptionChange):
    for key, value in body.model_dump(exclude_none=True).items():
        setattr(svc.assumptions, key, value)
    svc.save()
    return svc.assumptions.dict()


@app.post("/api/demo/reset")
async def reset():
    svc.reset()
    return {"ok": True}


@app.post("/api/demo/reset-swiggy-cart")
async def reset_cart():
    return await svc.reset_cart()


@app.post("/api/demo/flush-swiggy-cart")
async def flush_cart(confirmed: bool = False):
    if not confirmed:
        raise UserError("Flushing the Swiggy cart needs explicit confirmation", 409)
    await svc.swiggy.flush_cart(confirmed=True)
    svc.publish("cart")
    return {"ok": True}
