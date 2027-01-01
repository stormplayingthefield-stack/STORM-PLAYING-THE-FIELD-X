from __future__ import annotations

import json
import os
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
        self._secure_path(self.path.parent, 0o700)
        self.cipher = Fernet(required_env("TOKEN_ENCRYPTION_KEY").encode("ascii"))
        previous_umask = os.umask(0o077)
        try:
            with sqlite3.connect(self.path) as db:
                db.execute("PRAGMA journal_mode=WAL")
                db.execute(
                    "CREATE TABLE IF NOT EXISTS oauth_tokens "
                    "(account_key TEXT PRIMARY KEY, encrypted_payload BLOB NOT NULL, updated_at INTEGER NOT NULL)"
                )
                db.execute(
                    "CREATE TABLE IF NOT EXISTS oauth_states "
                    "(state_hash TEXT PRIMARY KEY, encrypted_verifier BLOB NOT NULL, expires_at INTEGER NOT NULL)"
                )
        finally:
            os.umask(previous_umask)
        self._secure_path(self.path, 0o600)
        # WAL/SHM files live inside the private 0700 directory. Tighten any
        # sidecars already created; later sidecars inherit the protected directory.
        for suffix in ("-wal", "-shm"):
            sidecar = Path(f"{self.path}{suffix}")
            if sidecar.exists():
                self._secure_path(sidecar, 0o600)

    @staticmethod
    def _secure_path(path: Path, mode: int) -> None:
        if os.name == "nt":
            return
        try:
            os.chmod(path, mode)
        except OSError as exc:
            raise RuntimeError(f"Unable to secure permissions for {path.name}.") from exc

    def save(self, payload: dict[str, Any], account_key: str = "default") -> None:
        encrypted = self.cipher.encrypt(json.dumps(payload).encode("utf-8"))
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO oauth_tokens(account_key, encrypted_payload, updated_at) "
                "VALUES(?,?,?) ON CONFLICT(account_key) DO UPDATE SET "
                "encrypted_payload=excluded.encrypted_payload, updated_at=excluded.updated_at",
                (account_key, encrypted, int(time.time())),
            )

    def load(self, account_key: str = "default") -> dict[str, Any] | None:
        with sqlite3.connect(self.path) as db:
            row = db.execute(
                "SELECT encrypted_payload FROM oauth_tokens WHERE account_key=?", (account_key,)
            ).fetchone()
        if row is None:
            return None
        return json.loads(self.cipher.decrypt(row[0]).decode("utf-8"))

    def save_oauth_state(self, state: str, verifier: str, ttl_seconds: int = 600) -> None:
        import hashlib

        state_hash = hashlib.sha256(state.encode("utf-8")).hexdigest()
        encrypted = self.cipher.encrypt(verifier.encode("utf-8"))
        now = int(time.time())
        with sqlite3.connect(self.path) as db:
            db.execute("DELETE FROM oauth_states WHERE expires_at <= ?", (now,))
            db.execute(
                "INSERT INTO oauth_states(state_hash, encrypted_verifier, expires_at) VALUES(?,?,?)",
                (state_hash, encrypted, now + ttl_seconds),
            )

    def consume_oauth_state(self, state: str) -> str | None:
        import hashlib

        state_hash = hashlib.sha256(state.encode("utf-8")).hexdigest()
        with sqlite3.connect(self.path, timeout=10) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT encrypted_verifier, expires_at FROM oauth_states WHERE state_hash=?",
                (state_hash,),
            ).fetchone()
            db.execute("DELETE FROM oauth_states WHERE state_hash=?", (state_hash,))
            db.commit()
        if row is None or int(row[1]) <= int(time.time()):
            return None
        return self.cipher.decrypt(row[0]).decode("utf-8")
