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


def test_oauth_state_is_encrypted_single_use_and_expires(tmp_path, monkeypatch):
    key = Fernet.generate_key().decode()
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", key)
    path = tmp_path / "tokens.sqlite3"
    store = TokenStore(path)

    store.save_oauth_state("state-value-that-is-long-enough", "pkce-verifier-secret")
    raw = path.read_bytes()
    assert b"pkce-verifier-secret" not in raw
    assert store.consume_oauth_state("state-value-that-is-long-enough") == "pkce-verifier-secret"
    assert store.consume_oauth_state("state-value-that-is-long-enough") is None


def test_expired_oauth_state_is_rejected(tmp_path, monkeypatch):
    key = Fernet.generate_key().decode()
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", key)
    store = TokenStore(tmp_path / "tokens.sqlite3")

    store.save_oauth_state("expired-state-value-long-enough", "verifier", ttl_seconds=0)
    assert store.consume_oauth_state("expired-state-value-long-enough") is None


def test_token_store_uses_private_directory_and_file_modes(tmp_path, monkeypatch):
    import os
    import stat

    if os.name == "nt":
        return
    key = Fernet.generate_key().decode()
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", key)
    path = tmp_path / "private" / "tokens.sqlite3"
    store = TokenStore(path)
    store.save({"access_token": "test"})
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
