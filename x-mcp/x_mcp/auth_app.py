from __future__ import annotations

from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import RedirectResponse

from .oauth import build_authorization_url, exchange_code
from .settings import config_path, required_env
from .token_store import TokenStore

app = FastAPI(title="Storm X OAuth callback", docs_url=None, redoc_url=None)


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
    _store().save_oauth_state(state, verifier, ttl_seconds=600)
    return RedirectResponse(url)


@app.get("/oauth/callback")
async def oauth_callback(
    state: str = Query(..., min_length=20, max_length=256),
    code: str | None = None,
    error: str | None = None,
):
    pending_verifier = _store().consume_oauth_state(state)
    if not pending_verifier:
        raise HTTPException(status_code=400, detail="OAuth state is invalid, expired, or already used.")
    if error:
        raise HTTPException(status_code=400, detail="X authorisation was declined or failed.")
    if not code:
        raise HTTPException(status_code=400, detail="OAuth callback did not include an authorisation code.")
    try:
        tokens = await exchange_code(code, pending_verifier, _redirect_uri())
        granted = set((tokens.get("scope") or "").split())
        required = {"tweet.read", "users.read", "offline.access"}
        if not required.issubset(granted) or "tweet.write" in granted:
            raise ValueError("X returned an unexpected OAuth scope set.")
        _store().save(tokens)
    except Exception as exc:
        # Do not return provider response bodies or credential details to the browser.
        raise HTTPException(status_code=502, detail="X token exchange or secure storage failed.") from exc
    return {"status": "connected", "message": "X authorisation stored securely. Read-only scopes only."}
