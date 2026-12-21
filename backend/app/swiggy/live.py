"""Real Swiggy Food MCP over Streamable HTTP. One session per call keeps lifecycle simple."""
import asyncio
import json
import time

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from .. import config
from . import oauth
from .base import SwiggyError


def read_tool_data(result) -> dict:
    """Mirrors the helper in the Swiggy 'Read tool results' docs."""
    structured = result.structured_content
    text = next((b.text for b in result.content or [] if b.type == "text"), None)
    envelope = None
    if text:
        try:
            envelope = json.loads(text)
        except json.JSONDecodeError:
            pass
    failed = lambda p: isinstance(p, dict) and p.get("success") is False
    if result.is_error or failed(structured) or failed(envelope):
        error = next((p["error"] for p in (structured, envelope) if isinstance(p, dict) and p.get("error")), None)
        message = error.get("message") if isinstance(error, dict) else error
        raise SwiggyError(message or text or "Tool call failed")
    payload = structured or envelope
    if not isinstance(payload, dict):
        raise SwiggyError("Tool result has no machine-readable payload")
    if "data" in payload and ("success" in payload):
        siblings = {k: v for k, v in payload.items() if k not in ("success", "message", "data")}
        data = payload["data"]
        return {**siblings, **data} if isinstance(data, dict) else data
    return payload


class LiveBackend:
    """One persistent MCP session, as Swiggy asks: a single owner task holds the connection open and
    runs requests one at a time. After a failure it backs off instead of reconnecting in a loop."""

    IDLE_CLOSE_S = 600

    def __init__(self, store=None):
        self.store = store or oauth.DEFAULT
        self._queue: asyncio.Queue | None = None
        self._task: asyncio.Task | None = None
        self.connects = 0
        self._failures = 0
        self._retry_at = 0.0

    def signed_in(self) -> bool:
        return oauth.signed_in(self.store)

    async def _run(self, fn):
        loop = asyncio.get_running_loop()
        if time.monotonic() < self._retry_at:
            wait = int(self._retry_at - time.monotonic()) + 1
            raise SwiggyError(f"Swiggy MCP is cooling down after an error; retrying in {wait}s")
        if self._task is None or self._task.done():
            self._queue = asyncio.Queue()
            self._task = asyncio.create_task(self._owner(self._queue))
        future = loop.create_future()
        self._queue.put_nowait((fn, future))
        try:
            return await asyncio.wait_for(asyncio.shield(future), timeout=config.LIVE_TIMEOUT_S * 2 + 2)
        except asyncio.TimeoutError:
            raise SwiggyError(f"Swiggy MCP timed out after {config.LIVE_TIMEOUT_S:.0f}s")

    async def _owner(self, queue: asyncio.Queue):
        try:
            token = await oauth.access_token(self.store)
            async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {token}"}, timeout=config.LIVE_TIMEOUT_S) as http:
                async with streamable_http_client(config.MCP_URL, http_client=http) as streams:
                    async with ClientSession(streams[0], streams[1]) as session:
                        await asyncio.wait_for(session.initialize(), config.LIVE_TIMEOUT_S)
                        self.connects += 1
                        self._failures = 0
                        while True:
                            try:
                                fn, future = await asyncio.wait_for(queue.get(), self.IDLE_CLOSE_S)
                            except asyncio.TimeoutError:
                                return  # idle: close quietly, reconnect on next use
                            try:
                                result = await asyncio.wait_for(fn(session), config.LIVE_TIMEOUT_S)
                            except SwiggyError as exc:  # the tool said no; the connection is fine
                                if not future.done():
                                    future.set_exception(exc)
                                continue
                            except BaseException as exc:  # connection trouble: drop it and say so
                                if not future.done():
                                    future.set_exception(SwiggyError(describe(exc)))
                                raise
                            if not future.done():
                                future.set_result(result)
        except asyncio.CancelledError:
            raise
        except BaseException as exc:
            self._failures += 1
            self._retry_at = time.monotonic() + min(15 * 4 ** (self._failures - 1), 900)  # 15s, 1m, 4m, 15m  # a throttled gateway needs quiet, not retries
            failure = SwiggyError(describe(exc))
            while not queue.empty():  # anyone still waiting gets the same answer
                _, future = queue.get_nowait()
                if not future.done():
                    future.set_exception(failure)

    async def call(self, tool: str, args: dict) -> dict:
        async def run(session):
            return read_tool_data(await session.call_tool(tool, args))
        return await self._run(run)

    async def save_tool_schemas(self):
        """Input schemas are the authority for cartItems; kept locally for checking."""
        listed = await self._run(lambda session: session.list_tools())
        config.SECRETS_DIR.mkdir(exist_ok=True)
        (config.SECRETS_DIR / "tools.json").write_text(json.dumps(
            {t.name: t.input_schema for t in listed.tools}, indent=2))

    async def close(self):
        if self._task and not self._task.done():
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)


def describe(exc: BaseException) -> str:
    """Unwraps TaskGroup noise into one readable line."""
    while getattr(exc, "exceptions", None):
        exc = exc.exceptions[0]
    return str(exc) or type(exc).__name__
