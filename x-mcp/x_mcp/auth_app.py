from __future__ import annotations

import time
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import RedirectResponse

from .oauth import build_authorization_url, exchange_code
from .settings import config_path, required_env
from .token_store import TokenStore

app = FastAPI(title="Storm X OAuth callback", docs_url=None, redoc_url=None)
# Development-only, single-process state store. Replace with shared TTL storage before
# running multiple workers or replicas; see README production checklist.
_pending: dict[str, tuple[str, float]] = {}


def _redirect_uri() -> str:
    uri = required_env("X_REDIRECT_URI")
    parsed = urlparse(uri)
    if parsed.scheme != "https" and parsed.hostname not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("X_REDIRECT_URI must use HTTPS except for localhost development.")
    return uri


def _store() -> TokenStore:
    return TokenStore(config_path("TOKEN_DB_PATH", "data/x_tokens.sqlite3"))


@app.get("/oauth/start")
async def oauth_start():
    url, state, verifier = build_authorization_url(_redirect_uri())
    now = time.time()
    for key, (_, created) in list(_pending.items()):
        if now - created > 600:
            _pending.pop(key, None)
    _pending[state] = (verifier, now)
    return RedirectResponse(url)


@app.get("/oauth/callback")
async def oauth_callback(
    state: str = Query(...),
    code: str | None = None,
    error: str | None = None,
):
    if error:
        # Do not reflect provider-supplied error descriptions into the response.
        _pending.pop(state, None)
        raise HTTPException(status_code=400, detail="X authorisation was declined or failed.")
    if not code:
        raise HTTPException(status_code=400, detail="OAuth callback did not include an authorisation code.")
    pending = _pending.pop(state, None)
    if not pending or time.time() - pending[1] > 600:
        raise HTTPException(status_code=400, detail="OAuth state is invalid or expired.")
    try:
        tokens = await exchange_code(code, pending[0], _redirect_uri())
        _store().save(tokens)
    except Exception as exc:
        # Do not return provider response bodies or credential details to the browser.
        raise HTTPException(status_code=502, detail="X token exchange or secure storage failed.") from exc
    return {"status": "connected", "message": "X authorisation stored securely. Read-only scopes only."}
