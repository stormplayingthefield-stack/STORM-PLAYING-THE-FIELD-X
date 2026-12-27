from __future__ import annotations

import time
from typing import Any
from urllib.parse import quote

import httpx

from .oauth import refresh_access_token, validate_read_only_scopes
from .settings import config_path, env
from .token_store import TokenStore


class XClient:
    def __init__(self):
        self._store: TokenStore | None = None
        self.base = (env("X_API_BASE", "https://api.x.com/2") or "").rstrip("/")

    @property
    def store(self) -> TokenStore:
        # Delay key/database access until a token operation is actually requested.
        # This lets the MCP bridge start before an X account is connected.
        if self._store is None:
            self._store = TokenStore(config_path("TOKEN_DB_PATH", "data/x_tokens.sqlite3"))
        return self._store

    async def _access_token(self) -> tuple[str, set[str]]:
        tokens = self.store.load()
        if not tokens:
            raise RuntimeError("X is not connected. Complete OAuth at /oauth/start.")
        expires_at = int(tokens.get("obtained_at", 0)) + int(tokens.get("expires_in", 0))
        if expires_at and time.time() >= expires_at - 90:
            refresh = tokens.get("refresh_token")
            if not refresh:
                raise RuntimeError("X access token expired and no refresh token is available; reconnect X.")
            previous_scopes = set((tokens.get("scope") or "").split())
            updated = await refresh_access_token(refresh)
            if not updated.get("refresh_token"):
                updated["refresh_token"] = refresh
            if not updated.get("scope"):
                updated["scope"] = " ".join(sorted(previous_scopes))
            refreshed_scopes = set((updated.get("scope") or "").split())
            if not validate_read_only_scopes(refreshed_scopes):
                raise RuntimeError("X token refresh returned an unexpected scope set; reconnect and review the grant.")
            self.store.save(updated)
            tokens = updated
        return str(tokens["access_token"]), set((tokens.get("scope") or "").split())

    async def get(self, path: str, params: dict[str, Any] | None = None) -> dict:
        token, _ = await self._access_token()
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.get(
                f"{self.base}/{path.lstrip('/')}",
                params=params,
                headers={"Authorization": f"Bearer {token}"},
            )
            response.raise_for_status()
            return response.json()

    async def search_posts(self, query: str, max_results: int = 10) -> dict:
        return await self.get("tweets/search/recent", {
            "query": query,
            "max_results": max(10, min(max_results, 100)),
            "tweet.fields": "created_at,public_metrics,lang,author_id,conversation_id",
        })

    async def user_by_username(self, username: str) -> dict:
        safe = quote(username.lstrip("@"), safe="")
        return await self.get(f"users/by/username/{safe}", {
            "user.fields": "description,public_metrics,verified,created_at",
        })

    async def user_posts(self, user_id: str, max_results: int = 10) -> dict:
        safe_id = quote(user_id, safe="")
        return await self.get(f"users/{safe_id}/tweets", {
            "max_results": max(5, min(max_results, 100)),
            "tweet.fields": "created_at,public_metrics,lang,conversation_id",
        })
