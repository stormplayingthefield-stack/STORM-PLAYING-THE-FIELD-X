import json

from cryptography.fernet import Fernet

from x_mcp.token_store import TokenStore


def test_token_store_round_trip_and_encryption(tmp_path, monkeypatch):
    key = Fernet.generate_key().decode()
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", key)
    path = tmp_path / "tokens.sqlite3"
    store = TokenStore(path)
    payload = {"access_token": "secret-access", "refresh_token": "secret-refresh", "scope": "tweet.read users.read"}
    store.save(payload)
    assert store.load() == payload
    raw = path.read_bytes()
    assert b"secret-access" not in raw
    assert b"secret-refresh" not in raw
