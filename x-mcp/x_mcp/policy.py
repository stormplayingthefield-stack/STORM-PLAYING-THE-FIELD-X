from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


class PermissionDenied(PermissionError):
    pass


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Expected a YAML mapping in {path}")
    return data


def require_operation(operation: str, required_scope: str, granted_scopes: set[str], policy: dict[str, Any]) -> None:
    permissions = policy.get("permissions", {})
    safety = policy.get("safety", {})
    if safety.get("deny_unlisted_operations", True) is not True:
        raise PermissionDenied("Deny-by-default policy must remain enabled.")
    if safety.get("writes_enabled", False) is not False:
        raise PermissionDenied("This release is read-only; write operations are disabled.")
    if permissions.get(operation) is not True:
        raise PermissionDenied(f"Operation '{operation}' is disabled by local policy.")
    if required_scope not in granted_scopes:
        raise PermissionDenied(f"X authorisation is missing required scope: {required_scope}")
