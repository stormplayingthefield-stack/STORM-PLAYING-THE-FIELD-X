from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet

from .settings import required_env


class TokenStore:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.cipher = Fernet(required_env("TOKEN_ENCRYPTION_KEY").encode("ascii"))
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS oauth_tokens (account_key TEXT PRIMARY KEY, encrypted_payload BLOB NOT NULL, updated_at INTEGER NOT NULL)")

    def save(self, payload: dict[str, Any], account_key: str = "default") -> None:
        encrypted = self.cipher.encrypt(json.dumps(payload).encode("utf-8"))
        with sqlite3.connect(self.path) as db:
            db.execute("INSERT INTO oauth_tokens(account_key, encrypted_payload, updated_at) VALUES(?,?,?) ON CONFLICT(account_key) DO UPDATE SET encrypted_payload=excluded.encrypted_payload, updated_at=excluded.updated_at", (account_key, encrypted, int(time.time())))

    def load(self, account_key: str = "default") -> dict[str, Any] | None:
        with sqlite3.connect(self.path) as db:
            row = db.execute("SELECT encrypted_payload FROM oauth_tokens WHERE account_key=?", (account_key,)).fetchone()
        if row is None:
            return None
        return json.loads(self.cipher.decrypt(row[0]).decode("utf-8"))
