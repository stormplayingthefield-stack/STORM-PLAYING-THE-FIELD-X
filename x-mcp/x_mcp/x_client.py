from __future__ import annotations

import asyncio
import email.utils
import time
from typing import Any
from urllib.parse import quote, urlparse

import httpx

from .audit import record_event
from .oauth import refresh_access_token, validate_read_only_scopes
from .settings import config_path, env
from .token_store import TokenStore

_RETRYABLE_STATUS = {429, 500, 502, 503, 504}
_MAX_ATTEMPTS = 3
_MAX_RETRY_DELAY = 5.0


class XClient:
    def __init__(self):
        self._store: TokenStore | None = None
        self.base = (env("X_API_BASE", "https://api.x.com/2") or "").rstrip("/")
        parsed = urlparse(self.base)
        if (
            parsed.scheme != "https"
            or parsed.hostname != "api.x.com"
            or parsed.port not in (None, 443)
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path != "/2"
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("X_API_BASE must be exactly https://api.x.com/2.")

    @property
    def store(self) -> TokenStore:
        # Delay key/database access until a token operation is actually requested.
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
            if not validate_read_only_scopes(previous_scopes):
                raise RuntimeError("Stored X grant is not the approved read-only scope set; reconnect X.")
            try:
                updated = await refresh_access_token(refresh)
                if not updated.get("refresh_token"):
                    updated["refresh_token"] = refresh
                if not updated.get("scope"):
                    updated["scope"] = " ".join(sorted(previous_scopes))
                refreshed_scopes = set((updated.get("scope") or "").split())
                if not validate_read_only_scopes(refreshed_scopes):
                    raise RuntimeError("X token refresh returned an unexpected scope set.")
                self.store.save(updated)
                tokens = updated
                record_event("oauth_refresh", "allowed")
            except Exception:
                record_event("oauth_refresh", "failed", "refresh_error")
                raise RuntimeError("X token refresh failed or returned an unsafe scope grant.") from None
        scopes = set((tokens.get("scope") or "").split())
        if not validate_read_only_scopes(scopes):
            raise RuntimeError("Stored X grant is not the approved read-only scope set; reconnect X.")
        return str(tokens["access_token"]), scopes

    @staticmethod
    def _retry_delay(response: httpx.Response, attempt: int) -> float:
        value = response.headers.get("Retry-After")
        if value:
            try:
                delay = float(value)
            except ValueError:
                try:
                    parsed = email.utils.parsedate_to_datetime(value)
                    delay = max(0.0, parsed.timestamp() - time.time())
                except (TypeError, ValueError, OverflowError):
                    delay = float(attempt)
        else:
            delay = float(attempt)
        return min(max(delay, 0.0), _MAX_RETRY_DELAY)

    async def get(self, path: str, params: dict[str, Any] | None = None) -> dict:
        token, _ = await self._access_token()
        url = f"{self.base}/{path.lstrip('/')}"
        async with httpx.AsyncClient(timeout=25) as client:
            for attempt in range(1, _MAX_ATTEMPTS + 1):
                try:
                    response = await client.get(
                        url,
                        params=params,
                        headers={"Authorization": f"Bearer {token}"},
                    )
                except httpx.TransportError:
                    if attempt == _MAX_ATTEMPTS:
                        raise RuntimeError("X provider transport failed after bounded retries.") from None
                    await asyncio.sleep(min(float(attempt), _MAX_RETRY_DELAY))
                    continue
                if response.status_code in _RETRYABLE_STATUS and attempt < _MAX_ATTEMPTS:
                    await asyncio.sleep(self._retry_delay(response, attempt))
                    continue
                if response.is_error:
                    # Never include the provider response body in an exception.
                    raise RuntimeError(f"X provider returned HTTP {response.status_code}.")
                try:
                    payload = response.json()
                except ValueError:
                    raise RuntimeError("X provider returned an invalid JSON response.") from None
                if not isinstance(payload, dict):
                    raise RuntimeError("X provider returned an unexpected response shape.")
                return payload
        raise RuntimeError("X provider request failed after bounded retries.")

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
