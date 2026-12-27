from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Literal

logger = logging.getLogger("storm_x_mcp.audit")

Outcome = Literal["started", "allowed", "denied", "failed"]


def record_event(operation: str, outcome: Outcome, reason: str | None = None) -> None:
    """Emit an allow-listed audit record; never pass tokens, queries, or provider payloads."""
    event: dict[str, str] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": "x_mcp_operation",
        "operation": operation,
        "outcome": outcome,
    }
    if reason in {"policy_denied", "not_connected", "provider_error"}:
        event["reason"] = reason
    logger.info("%s", json.dumps(event, separators=(",", ":"), sort_keys=True))
