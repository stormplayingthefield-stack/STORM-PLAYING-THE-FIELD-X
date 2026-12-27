from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from .policy import load_yaml, require_operation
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
    require_operation(operation, scope, granted, permissions)


@mcp.tool()
async def x_search_posts(query: str, max_results: int = 10) -> dict:
    """Search recent public X posts. Availability depends on X API access tier."""
    _require("search_posts", "tweet.read")
    return await client.search_posts(query, max_results)


@mcp.tool()
async def x_get_user(username: str) -> dict:
    """Retrieve a public X user profile by username."""
    _require("read_users", "users.read")
    return await client.user_by_username(username)


@mcp.tool()
async def x_get_user_posts(user_id: str, max_results: int = 10) -> dict:
    """Retrieve recent posts for a public X user ID."""
    _require("read_user_posts", "tweet.read")
    return await client.user_posts(user_id, max_results)


if __name__ == "__main__":
    mcp.run()
