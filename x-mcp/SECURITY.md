# Security policy

## Current security boundary

This repository component is read-only. It requests only `tweet.read`, `users.read`, and `offline.access`. It does not implement post creation, deletion, liking, following, or direct messages.

The MCP server uses stdio only and opens no network listener. The local MCP host is the transport boundary. Run it under a least-privilege OS account, protect its executable/configuration/environment, and do not expose it through an unauthenticated HTTP wrapper. The OAuth callback is a separate service and must be loopback-bound for local use; production requires HTTPS and authenticated administrative access to OAuth initiation.

## Audit records

Each read-tool attempt is recorded as structured JSON with timestamp, operation, outcome, and an allow-listed reason code. Search text, usernames, user IDs, provider responses, exception messages, and all credentials are excluded. Route logs to a protected sink with retention and access controls appropriate to the deployment.

## Secrets

- Never commit X client secrets, access tokens, refresh tokens, encryption keys, or populated `.env` files.
- Store production secrets in a managed secret store.
- Keep the Fernet encryption key separate from the token database and rotate it using a documented migration procedure.
- Do not include bearer tokens or provider response bodies in logs or exception messages.
- Protect SQLite database, WAL, and SHM files and their parent directory.

## Deployment

- Use HTTPS for all non-local OAuth callback URLs.
- Use a shared, expiring server-side OAuth state store before enabling multiple workers or replicas.
- Restrict OAuth initiation to an authenticated administrator.
- Back up the encrypted token database securely and test recovery.
- Apply rate limits, monitoring, dependency updates, and incident response procedures.

## Future write access

Do not add write scopes or write tools without a separate review. Any future write operation must check both the actual scopes granted by X and a deny-by-default local policy, require explicit human approval, and produce an audit record. A configuration flag alone must never activate a write operation.
