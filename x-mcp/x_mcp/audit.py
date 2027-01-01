from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Literal

logger = logging.getLogger("storm_x_mcp.audit")

Outcome = Literal["started", "allowed", "denied", "failed"]
_ALLOWED_REASONS = {
    "policy_denied", "not_connected", "provider_error", "invalid_state",
    "oauth_declined", "missing_code", "unexpected_scopes", "token_exchange_error",
    "admin_auth_failed", "storage_error", "refresh_error",
}


def record_event(operation: str, outcome: Outcome, reason: str | None = None) -> None:
    """Emit an allow-listed audit record; never pass tokens, queries, or provider payloads."""
    event: dict[str, str] = {
        "timestamp": datetime.now(UTC).isoformat(),
        "event": "x_mcp_operation",
        "operation": operation,
        "outcome": outcome,
    }
    if reason in _ALLOWED_REASONS:
        event["reason"] = reason
    logger.info("%s", json.dumps(event, separators=(",", ":"), sort_keys=True))
