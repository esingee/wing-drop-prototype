"""Real Swiggy Food MCP over Streamable HTTP. One session per call keeps lifecycle simple."""
import asyncio
import json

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
    async def _with_session(self, fn):
        token = await oauth.access_token()

        async def run():
            async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {token}"},
                                          timeout=config.LIVE_TIMEOUT_S) as http:
                async with streamable_http_client(config.MCP_URL, http_client=http) as streams:
                    async with ClientSession(streams[0], streams[1]) as session:
                        await session.initialize()
                        return await fn(session)

        try:
            return await asyncio.wait_for(run(), timeout=config.LIVE_TIMEOUT_S)
        except asyncio.TimeoutError:
            raise SwiggyError(f"Swiggy MCP timed out after {config.LIVE_TIMEOUT_S:.0f}s")

    async def call(self, tool: str, args: dict) -> dict:
        return await self._with_session(lambda s: self._call(s, tool, args))

    async def _call(self, session, tool, args):
        return read_tool_data(await session.call_tool(tool, args))

    async def save_tool_schemas(self):
        """Input schemas are the authority for cartItems; kept locally for checking."""
        listed = await self._with_session(lambda s: s.list_tools())
        config.SECRETS_DIR.mkdir(exist_ok=True)
        (config.SECRETS_DIR / "tools.json").write_text(json.dumps(
            {t.name: t.input_schema for t in listed.tools}, indent=2))
