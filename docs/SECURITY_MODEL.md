# Security Model

## Protected assets

- OAuth access and refresh tokens.
- ChatGPT profile fields and account identifier encoded in the access token.
- Application API keys and the compatibility/control key.
- Model requests and responses.

## Trust assumptions

The operating-system user and processes running as that user are trusted. The project does
not attempt to isolate one local process from another process with the same user privileges.
The remote authentication and model backends are trusted to enforce subscription access.

## Network boundaries

- The API and dashboard bind to loopback only.
- Model endpoints require an enabled application Bearer key. Internal control endpoints accept
  only the compatibility/control key. Health exposes only readiness (200/503).
- Restricted application keys expose only their allowed models through `/v1/models`. Responses,
  Chat Completions and Images requests with a disallowed model or reasoning effort fail with `403`
  before an upstream request is created.
- CORS reflects browser-extension origins and explicitly configured origins; arbitrary web
  origins are rejected.
- Dashboard APIs require a random HttpOnly SameSite session cookie. Mutating requests also
  require a same-origin Host/Origin, JSON content type, and `X-Codex-Dashboard: 1`.
- Display name, email, raw plan type, and account ID are returned only by the authenticated local
  dashboard state endpoint. OAuth tokens and credential paths are never included.
- Dashboard pages deny framing and use a restrictive Content Security Policy.
- Outbound OAuth and model HTTPS requests verify certificates against the packaged CA bundle.
  `SSL_CERT_FILE` can replace it when an environment requires a private certificate authority.

## Credential storage

OAuth credentials and shared settings are stored as JSON files under `~/.codex_subscription`
with directory mode `0700` and file mode `0600`. Application-key metadata is stored in a `0600`
SQLite database containing only SHA-256 fingerprints, state, and usage metadata. Recoverable
application-key secrets are stored as generic-password items in macOS Keychain. On Linux, each
secret is stored in a separate regular file under a `0700` directory with file mode `0600` and
atomic replacement; this provides operating-system user isolation but not encryption at rest.
Model and reasoning permission allowlists are non-secret metadata in the same SQLite database.
The default compatibility key remains in the permission-restricted settings file during the
compatibility migration period.

## Usage and optional coordinator

Only the authenticated management UI exposes cross-key reports, budget administration
and node maintenance. The public `/v1/usage/view` shell contains no account data and
uses no dashboard credentials or third-party assets. Its two read-only data endpoints
require an enabled, unexpired Bearer key. They derive the key ID from authentication,
not request parameters, and return only its counters and aggregates, never detailed
logs, account-wide percentages, identifiers, prices or node information. Queries are
not metered as inference. Anyone sharing a key also shares its usage history. Use a
trusted HTTPS origin for remote access, never put secrets in URLs, and do not expose
the local dashboard or control endpoints.

The state response excludes the control key. Inference records contain IDs, bounded model
and effort labels, route, counters, timings, status and categorized errors, not prompts,
outputs, authorization headers, image bytes, client IPs or raw upstream error messages.
Do not put sensitive information into labels. Detailed logs expire after about 90 days
via incremental cleanup. Lifetime totals survive log expiry. The CLI and explicit key
reveal operation still display application secrets locally.

The optional coordinator listens on IPv4 loopback only. Its shared token is a separate
trust boundary: trusted nodes can validate fingerprints, reserve capacity, and report
usage. Protect local tunnel endpoints, use authenticated encrypted tunnels across hosts,
and rotate this file on the hub and all workers together on suspected exposure.
No OAuth tokens or raw application secrets are synchronized. Worker authentication
does not fall back to a local key on hub failure. Reserved usage may differ from final
usage. Logs are best effort and not a tamper-proof billing ledger.

## Out of scope

- A compromised local user account or process running as that user.
- Users deliberately exposing loopback services through a proxy or tunnel.
- Changes to unsupported upstream protocols, model availability, or provider policy.
- Abuse prevention beyond the limits enforced by the subscription backend.
- Exact per-token cutoff, transactional billing, and coordinator high availability.
