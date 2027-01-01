# Storm X MCP

Standalone, read-only X API connector for Storm Playing The Field. The MCP read-tool names and schemas are designed to remain stable if write capability is considered in a future, separately reviewed release.

## Initial safety boundary

- Requests only `tweet.read`, `users.read`, and `offline.access` during OAuth.
- Exposes only read operations: recent-post search, public user lookup, and a user's posts.
- Contains no publish, delete, like, follow, or DM tool.
- Denies unconfigured operations by default and verifies the scopes returned by X.
- Never logs or returns access or refresh tokens.
- Emits structured audit events for each read-tool attempt, denial, provider failure, and success. Audit records contain operation names and outcomes only, never search terms, user identifiers, provider payloads, or credentials.

## Development status

This is a security-hardened development scaffold, not a production deployment. OAuth state is persisted in SQLite, encrypted with the token-store Fernet key, expires after ten minutes, and is consumed once using a transaction. This supports multiple callback workers sharing the same protected SQLite database on one host; it is not a substitute for a managed shared database across hosts.

The MCP server is deliberately **stdio-only**. It does not open a network listener; the local MCP host launches the process and communicates over its stdin/stdout pipes. Protect the host account, process environment, executable, and configuration with operating-system access controls. Do not wrap this process in an unauthenticated HTTP transport. The OAuth callback service is separate. `/oauth/start` permits loopback callers only when `X_OAUTH_ADMIN_TOKEN` is unset; configure that secret and send it as `Authorization: Bearer ...` when the service is accessed remotely. Do not trust forwarded client-IP headers for this boundary. Use HTTPS for any non-local deployment.

Token storage creates a private 0700 data directory and restricts the database to 0600 on POSIX systems; SQLite sidecars remain protected by the directory. Production still requires a managed secret/KMS service, protected persistent storage, rate-limit/backoff handling, monitoring, and operational review. The shared admin bearer token is a minimal gate, not a substitute for SSO or a full administrative identity system.

## Setup

Requires Python 3.11+ and an X developer app with OAuth 2.0 enabled. Configure the callback URL to exactly match `X_REDIRECT_URI`.

```bash
cd x-mcp
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
cp .env.example .env
```

Generate a Fernet key outside Git and store it in your secret manager as `TOKEN_ENCRYPTION_KEY`:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Run the OAuth callback and MCP stdio server separately:

```bash
uvicorn x_mcp.auth_app:app --host 127.0.0.1 --port 8787
python -m x_mcp.server
```

Open `/oauth/start` on the local callback service to connect X. Keep the callback behind HTTPS outside local development. Do not expose the MCP stdio process to the public internet.

## OAuth scopes

`tweet.read users.read offline.access`

No write scopes are requested. The callback rejects unexpected grants, including `tweet.write`. Future write access would require explicit X re-authorisation and a separately reviewed implementation change. Existing read-tool contracts should remain unchanged.

## Tests

```bash
pytest
```

X API availability, search access, rate limits, and returned data depend on the developer account's X API access tier.
