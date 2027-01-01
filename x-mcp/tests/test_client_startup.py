import time

import pytest

import x_mcp.x_client as x_client_module
from x_mcp.oauth import SCOPES
from x_mcp.x_client import XClient


def test_client_can_start_without_x_encryption_key(monkeypatch, tmp_path):
    monkeypatch.delenv("TOKEN_ENCRYPTION_KEY", raising=False)
    monkeypatch.setenv("TOKEN_DB_PATH", str(tmp_path / "tokens.sqlite3"))

    client = XClient()

    assert client.base == "https://api.x.com/2"
    assert client._store is None


def test_client_rejects_untrusted_api_base(monkeypatch):
    monkeypatch.setenv("X_API_BASE", "https://attacker.example/2")
    with pytest.raises(ValueError, match="X_API_BASE"):
        XClient()


class FakeStore:
    def __init__(self, tokens):
        self.tokens = tokens
        self.saved = None

    def load(self):
        return self.tokens

    def save(self, tokens):
        self.saved = tokens


@pytest.mark.asyncio
async def test_refresh_rejects_unexpected_write_scope(monkeypatch):
    client = XClient()
    store = FakeStore({
        "access_token": "old-access",
        "refresh_token": "refresh",
        "scope": " ".join(SCOPES),
        "obtained_at": int(time.time()) - 7200,
        "expires_in": 3600,
    })
    client._store = store

    async def fake_refresh(_refresh):
        return {"access_token": "new-access", "scope": " ".join((*SCOPES, "tweet.write"))}

    monkeypatch.setattr(x_client_module, "refresh_access_token", fake_refresh)
    with pytest.raises(RuntimeError, match="unsafe scope grant"):
        await client._access_token()
    assert store.saved is None


@pytest.mark.asyncio
async def test_refresh_preserves_exact_read_scopes_when_provider_omits_scope(monkeypatch):
    client = XClient()
    store = FakeStore({
        "access_token": "old-access",
        "refresh_token": "refresh",
        "scope": " ".join(SCOPES),
        "obtained_at": int(time.time()) - 7200,
        "expires_in": 3600,
    })
    client._store = store

    async def fake_refresh(_refresh):
        return {"access_token": "new-access"}

    monkeypatch.setattr(x_client_module, "refresh_access_token", fake_refresh)
    token, scopes = await client._access_token()
    assert token == "new-access"
    assert scopes == set(SCOPES)
    assert store.saved["scope"] == " ".join(sorted(SCOPES))
    assert store.saved["refresh_token"] == "refresh"
