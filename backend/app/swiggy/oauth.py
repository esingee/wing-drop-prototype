"""OAuth 2.1 + PKCE. Tokens stay server-side in .secrets/ (git-ignored)."""
import base64
import hashlib
import json
import secrets
import time
from urllib.parse import urlencode

import httpx

from .. import config
from .base import SwiggyError

AUTH = "https://mcp.swiggy.com/auth"
CLIENT_FILE = config.SECRETS_DIR / "client.json"
_pending: dict[str, tuple[str, str, object]] = {}  # state -> (verifier, client_id, store that started it)
_client_ids: dict[str, str] = {}                  # hosted: registered once per process, never written to disk


def _save(path, data: dict):
    path.parent.mkdir(mode=0o700, exist_ok=True)
    path.touch(mode=0o600, exist_ok=True)
    path.chmod(0o600)
    path.write_text(json.dumps(data))


def _load(path) -> dict | None:
    return json.loads(path.read_text()) if path.exists() else None


class FileStore:
    """Local run: one signed-in user, tokens in .secrets/ (git-ignored)."""
    def __init__(self, path=None):
        self.path = path or config.SECRETS_DIR / "token.json"

    def get(self):
        return _load(self.path)

    def set(self, token: dict):
        _save(self.path, token)

    def clear(self):
        self.path.unlink(missing_ok=True)


class MemoryStore:
    """Hosted run: one per visitor, never touches disk, gone when the visitor's demo is dropped."""
    def __init__(self):
        self.token = None

    def get(self):
        return self.token

    def set(self, token: dict):
        self.token = token

    def clear(self):
        self.token = None


DEFAULT = FileStore()


async def _client_id() -> str:
    if config.HOSTED:
        if config.REDIRECT_URI not in _client_ids:
            _client_ids[config.REDIRECT_URI] = await _register()
        return _client_ids[config.REDIRECT_URI]
    saved = _load(CLIENT_FILE)
    if saved and saved.get("redirect_uri") == config.REDIRECT_URI:
        return saved["client_id"]
    client_id = await _register()
    _save(CLIENT_FILE, {"client_id": client_id, "redirect_uri": config.REDIRECT_URI})
    return client_id


async def _register() -> str:
    async with httpx.AsyncClient(timeout=config.LIVE_TIMEOUT_S) as http:
        r = await http.post(f"{AUTH}/register", json={
            "client_name": "Wing Drop prototype", "redirect_uris": [config.REDIRECT_URI],
            "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"],
            "token_endpoint_auth_method": "none"})
    if r.status_code >= 400:
        raise SwiggyError(f"Client registration refused ({r.status_code}). The redirect URI may need "
                          "registering with builders@swiggy.in")
    return r.json()["client_id"]


async def authorize_url(store=DEFAULT) -> str:
    client_id = await _client_id()
    if len(_pending) > 500:  # abandoned sign-ins
        _pending.pop(next(iter(_pending)))
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(24)
    _pending[state] = (verifier, client_id, store)
    return f"{AUTH}/authorize?" + urlencode({
        "response_type": "code", "client_id": client_id, "redirect_uri": config.REDIRECT_URI,
        "code_challenge": challenge, "code_challenge_method": "S256", "state": state, "scope": "mcp:tools"})


def _store_token(store, payload: dict, client_id: str):
    store.set({
        "access_token": payload["access_token"], "refresh_token": payload.get("refresh_token"),
        "expires_at": time.time() + payload.get("expires_in", 0), "client_id": client_id})


async def _token_request(body: dict) -> dict:
    async with httpx.AsyncClient(timeout=config.LIVE_TIMEOUT_S) as http:
        r = await http.post(f"{AUTH}/token", json=body)
    if r.status_code >= 400:
        raise SwiggyError(f"Token request failed ({r.status_code})")
    return r.json()


async def exchange(code: str, state: str, store=DEFAULT):
    """The store that finishes sign-in must be the one that started it (one visitor per sign-in)."""
    pending = _pending.get(state)
    if not pending or pending[2] is not store:
        raise SwiggyError("Unknown or reused sign-in state; start sign-in again")
    verifier, client_id, _ = _pending.pop(state)
    payload = await _token_request({
        "grant_type": "authorization_code", "code": code, "code_verifier": verifier,
        "redirect_uri": config.REDIRECT_URI, "client_id": client_id})
    _store_token(store, payload, client_id)


async def access_token(store=DEFAULT) -> str:
    token = store.get()
    if not token:
        raise SwiggyError("Not signed in to Swiggy")
    if token["expires_at"] - time.time() > 60:
        return token["access_token"]
    if not token.get("refresh_token") or token["expires_at"] < time.time():
        raise SwiggyError("Swiggy sign-in expired; sign in again")
    payload = await _token_request({"grant_type": "refresh_token", "refresh_token": token["refresh_token"]})
    _store_token(store, payload, token["client_id"])
    return payload["access_token"]


def signed_in(store=DEFAULT) -> bool:
    token = store.get()
    return bool(token and token["expires_at"] > time.time())


def sign_out(store=DEFAULT):
    store.clear()
