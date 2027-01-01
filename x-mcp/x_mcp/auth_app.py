from __future__ import annotations

import hmac
import ipaddress
import os
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import RedirectResponse

from .audit import record_event
from .oauth import build_authorization_url, exchange_code, validate_read_only_scopes
from .settings import config_path, required_env
from .token_store import TokenStore

app = FastAPI(title="Storm X OAuth callback", docs_url=None, redoc_url=None)


def _redirect_uri() -> str:
    uri = required_env("X_REDIRECT_URI")
    parsed = urlparse(uri)
    if parsed.scheme != "https" and parsed.hostname not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("X_REDIRECT_URI must use HTTPS except for localhost development.")
    return uri


def _require_admin_access(request: Request) -> None:
    configured_token = os.getenv("X_OAUTH_ADMIN_TOKEN")
    authorization = request.headers.get("authorization", "")
    if configured_token:
        supplied = authorization.removeprefix("Bearer ").strip() if authorization.startswith("Bearer ") else ""
        if not hmac.compare_digest(supplied, configured_token):
            raise HTTPException(status_code=401, detail="OAuth initiation requires administrator authentication.")
        return

    client_host = request.client.host if request.client else ""
    try:
        is_loopback = ipaddress.ip_address(client_host).is_loopback
    except ValueError:
        is_loopback = client_host == "localhost"
    if not is_loopback:
        raise HTTPException(
            status_code=503,
            detail="Set X_OAUTH_ADMIN_TOKEN before exposing OAuth initiation beyond loopback.",
        )


def _store() -> TokenStore:
    return TokenStore(config_path("TOKEN_DB_PATH", "data/x_tokens.sqlite3"))


@app.get("/oauth/start")
async def oauth_start(request: Request):
    try:
        _require_admin_access(request)
    except HTTPException:
        record_event("oauth_start", "denied", "admin_auth_failed")
        raise
    record_event("oauth_start", "started")
    try:
        url, state, verifier = build_authorization_url(_redirect_uri())
        _store().save_oauth_state(state, verifier, ttl_seconds=600)
    except Exception:  # noqa: BLE001 - sanitize all setup/storage failures at the HTTP boundary.
        record_event("oauth_start", "failed", "storage_error")
        raise HTTPException(status_code=503, detail="OAuth initiation could not be prepared securely.") from None
    record_event("oauth_start", "allowed")
    return RedirectResponse(url)


@app.get("/oauth/callback")
async def oauth_callback(
    state: str = Query(..., min_length=20, max_length=256),
    code: str | None = None,
    error: str | None = None,
):
    record_event("oauth_callback", "started")
    pending_verifier = _store().consume_oauth_state(state)
    if not pending_verifier:
        record_event("oauth_callback", "denied", "invalid_state")
        raise HTTPException(status_code=400, detail="OAuth state is invalid, expired, or already used.")
    if error:
        record_event("oauth_callback", "denied", "oauth_declined")
        raise HTTPException(status_code=400, detail="X authorisation was declined or failed.")
    if not code:
        record_event("oauth_callback", "denied", "missing_code")
        raise HTTPException(status_code=400, detail="OAuth callback did not include an authorisation code.")
    try:
        tokens = await exchange_code(code, pending_verifier, _redirect_uri())
        granted = set((tokens.get("scope") or "").split())
        if not validate_read_only_scopes(granted):
            record_event("oauth_callback", "denied", "unexpected_scopes")
            raise ValueError("Unexpected OAuth scope set.")
        _store().save(tokens)
    except Exception:  # noqa: BLE001 - prevent provider or storage details reaching the browser.
        record_event("oauth_callback", "failed", "token_exchange_error")
        raise HTTPException(status_code=502, detail="X token exchange or secure storage failed.") from None
    record_event("oauth_callback", "allowed")
    return {"status": "connected", "message": "X authorisation stored securely. Read-only scopes only."}
