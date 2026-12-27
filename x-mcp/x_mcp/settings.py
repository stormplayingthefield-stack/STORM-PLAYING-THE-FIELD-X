from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name, default)
    return value.strip() if isinstance(value, str) and value.strip() else None


def required_env(name: str) -> str:
    value = env(name)
    if not value:
        raise RuntimeError(f"Required environment variable is not configured: {name}")
    return value


def config_path(name: str, default: str) -> Path:
    return Path(env(name, str(ROOT / default)) or "").expanduser().resolve()
