from urllib.parse import parse_qs, urlparse

from x_mcp.oauth import (
    SCOPES,
    build_authorization_url,
    create_pkce_pair,
    validate_read_only_scopes,
)


def test_pkce_pair_is_s256_compatible():
    import base64
    import hashlib

    verifier, challenge = create_pkce_pair()
    expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    assert challenge == expected
    assert len(verifier) >= 43


def test_authorization_url_requests_only_read_scopes(monkeypatch):
    monkeypatch.setenv("X_CLIENT_ID", "test-client")
    url, state, verifier = build_authorization_url("https://example.test/oauth/callback")
    query = parse_qs(urlparse(url).query)
    assert query["response_type"] == ["code"]
    assert query["client_id"] == ["test-client"]
    assert query["redirect_uri"] == ["https://example.test/oauth/callback"]
    assert set(query["scope"][0].split()) == set(SCOPES)
    assert "tweet.write" not in query["scope"][0]
    assert query["code_challenge_method"] == ["S256"]
    assert state
    assert verifier


def test_scope_validation_rejects_write_and_unexpected_scopes():
    assert validate_read_only_scopes(set(SCOPES))
    assert not validate_read_only_scopes(set(SCOPES) | {"tweet.write"})
    assert not validate_read_only_scopes(set(SCOPES) | {"like.write"})
    assert not validate_read_only_scopes({"tweet.read", "users.read"})
