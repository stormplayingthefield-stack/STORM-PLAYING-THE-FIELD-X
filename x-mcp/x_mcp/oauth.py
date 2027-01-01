from __future__ import annotations

import base64
import hashlib
import os
import secrets
import time
from urllib.parse import urlencode

import httpx

from .settings import required_env

AUTHORIZE_URL = "https://x.com/i/oauth2/authorize"
TOKEN_URL = "https://api.x.com/2/oauth2/token"
SCOPES = ("tweet.read", "users.read", "offline.access")


def validate_read_only_scopes(granted: set[str]) -> bool:
    """Accept only the exact initial read-only OAuth grant."""
    return granted == set(SCOPES)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def create_pkce_pair() -> tuple[str, str]:
    verifier = _b64url(secrets.token_bytes(32))
    challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
    return verifier, challenge


def build_authorization_url(redirect_uri: str) -> tuple[str, str, str]:
    state = secrets.token_urlsafe(32)
    verifier, challenge = create_pkce_pair()
    query = urlencode({
        "response_type": "code",
        "client_id": required_env("X_CLIENT_ID"),
        "redirect_uri": redirect_uri,
        "scope": " ".join(SCOPES),
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    })
    return f"{AUTHORIZE_URL}?{query}", state, verifier


async def _token_request(data: dict[str, str]) -> dict:
    auth = None
    client_secret = os.getenv("X_CLIENT_SECRET")
    if client_secret:
        auth = (required_env("X_CLIENT_ID"), client_secret)
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(TOKEN_URL, data=data, auth=auth)
        response.raise_for_status()
        payload = response.json()
    payload["obtained_at"] = int(time.time())
    return payload


async def exchange_code(code: str, verifier: str, redirect_uri: str) -> dict:
    return await _token_request({
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
        "code_verifier": verifier,
        "client_id": required_env("X_CLIENT_ID"),
    })


async def refresh_access_token(refresh_token: str) -> dict:
    return await _token_request({
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": required_env("X_CLIENT_ID"),
    })
