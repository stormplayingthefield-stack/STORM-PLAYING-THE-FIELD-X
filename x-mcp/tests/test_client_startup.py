from x_mcp.x_client import XClient


def test_client_can_start_without_x_encryption_key(monkeypatch, tmp_path):
    monkeypatch.delenv("TOKEN_ENCRYPTION_KEY", raising=False)
    monkeypatch.setenv("TOKEN_DB_PATH", str(tmp_path / "tokens.sqlite3"))

    client = XClient()

    assert client.base == "https://api.x.com/2"
    assert client._store is None
