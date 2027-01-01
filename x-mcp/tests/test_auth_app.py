from fastapi import HTTPException
from starlette.requests import Request

from x_mcp.auth_app import _require_admin_access


def make_request(host: str, authorization: str = "") -> Request:
    return Request({
        "type": "http",
        "method": "GET",
        "path": "/oauth/start",
        "headers": [(b"authorization", authorization.encode())] if authorization else [],
        "client": (host, 12345),
        "server": ("127.0.0.1", 8787),
        "scheme": "http",
    })


def test_oauth_start_allows_loopback_without_admin_token(monkeypatch):
    monkeypatch.delenv("X_OAUTH_ADMIN_TOKEN", raising=False)
    _require_admin_access(make_request("127.0.0.1"))


def test_oauth_start_rejects_remote_without_admin_token(monkeypatch):
    monkeypatch.delenv("X_OAUTH_ADMIN_TOKEN", raising=False)
    try:
        _require_admin_access(make_request("203.0.113.10"))
    except HTTPException as exc:
        assert exc.status_code == 503
    else:
        raise AssertionError("Remote OAuth initiation must be blocked without an admin token.")


def test_oauth_start_requires_matching_bearer_token(monkeypatch):
    monkeypatch.setenv("X_OAUTH_ADMIN_TOKEN", "expected-secret")
    try:
        _require_admin_access(make_request("203.0.113.10", "Bearer wrong-secret"))
    except HTTPException as exc:
        assert exc.status_code == 401
    else:
        raise AssertionError("Incorrect admin token must be rejected.")
    _require_admin_access(make_request("203.0.113.10", "Bearer expected-secret"))
