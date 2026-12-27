# Security policy

## Current security boundary

This repository component is read-only. It requests only `tweet.read`, `users.read`, and `offline.access`. It does not implement post creation, deletion, liking, following, or direct messages.

## Secrets

- Never commit X client secrets, access tokens, refresh tokens, encryption keys, or populated `.env` files.
- Store production secrets in a managed secret store.
- Keep the Fernet encryption key separate from the token database and rotate it using a documented migration procedure.
- Do not include bearer tokens or provider response bodies in logs or exception messages.

## Deployment

- Use HTTPS for all non-local OAuth callback URLs.
- Use a shared, expiring server-side OAuth state store before enabling multiple workers or replicas.
- Restrict the OAuth callback service to the intended deployment and protect the MCP transport with its own authentication.
- Back up the encrypted token database securely and test recovery.
- Apply rate limits, monitoring, dependency updates, and incident response procedures.

## Future write access

Do not add write scopes or write tools without a separate review. Any future write operation must check both the actual scopes granted by X and a deny-by-default local policy, require explicit human approval, and produce an audit record. A configuration flag alone must never activate a write operation.
