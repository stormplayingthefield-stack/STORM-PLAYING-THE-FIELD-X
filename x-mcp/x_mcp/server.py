from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from mcp.server.fastmcp import FastMCP

from .audit import record_event
from .oauth import validate_read_only_scopes
from .policy import PermissionDenied, load_yaml, require_operation
from .settings import config_path
from .x_client import XClient

mcp = FastMCP("Storm Playing The Field — X (read-only)")
client = XClient()
permissions = load_yaml(config_path("PERMISSIONS_FILE", "config/permissions.yaml"))


def _require(operation: str, scope: str) -> None:
    tokens = client.store.load()
    if not tokens:
        raise RuntimeError("X is not connected. Complete OAuth at /oauth/start.")
    granted = set((tokens.get("scope") or "").split())
    # Enforce the complete initial grant at every tool boundary, not only at OAuth.
    if not validate_read_only_scopes(granted):
        raise PermissionDenied("The stored X grant is not the approved read-only scope set.")
    require_operation(operation, scope, granted, permissions)


async def _audited_read(
    operation: str,
    scope: str,
    action: Callable[[], Awaitable[dict[str, Any]]],
) -> dict[str, Any]:
    record_event(operation, "started")
    try:
        _require(operation, scope)
    except PermissionDenied:
        record_event(operation, "denied", "policy_denied")
        raise
    except RuntimeError:
        record_event(operation, "denied", "not_connected")
        raise
    try:
        result = await action()
    except Exception:
        # Do not propagate provider exceptions: they may contain response bodies or request data.
        record_event(operation, "failed", "provider_error")
        raise RuntimeError("X provider request failed. Check the protected audit log.") from None
    record_event(operation, "allowed")
    return result


@mcp.tool()
async def x_search_posts(query: str, max_results: int = 10) -> dict:
    """Search recent public X posts. Availability depends on X API access tier."""
    return await _audited_read(
        "search_posts", "tweet.read",
        lambda: client.search_posts(query, max_results),
    )


@mcp.tool()
async def x_get_user(username: str) -> dict:
    """Retrieve a public X user profile by username."""
    return await _audited_read(
        "read_users", "users.read",
        lambda: client.user_by_username(username),
    )


@mcp.tool()
async def x_get_user_posts(user_id: str, max_results: int = 10) -> dict:
    """Retrieve recent posts for a public X user ID."""
    return await _audited_read(
        "read_user_posts", "tweet.read",
        lambda: client.user_posts(user_id, max_results),
    )


if __name__ == "__main__":
    # Deliberately use MCP stdio only. Do not replace with an unauthenticated HTTP transport.
    mcp.run(transport="stdio")
