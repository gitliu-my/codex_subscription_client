# Architecture

```text
CLI / browser dashboard / Python caller
             |
             v
      codex_subscription
       |      |       |
       |      |       +-- Local dashboard (loopback only)
       |      +---------- OpenAI-compatible API (loopback + application Bearer keys)
       +----------------- OAuth and subscription client
                              |
                              v
                    OpenAI authentication/backend
```

## Modules

- `metrics.py`: per-inference observation of raw upstream events before Chat/image conversion.
- `meter.py`: read-only authentication connection, bounded batch writer, SQLite reservations
  and idempotent settlement by request ID. Unlimited calls queue a single metadata record.
  Token-limited calls reserve against all active periods under BEGIN IMMEDIATE. Live workers
  renew in-flight leases; after 15 minutes without renewal the sweeper releases abandoned
  concurrency and retains reserved tokens as estimates.
- `reports.py`: dashboard queries and separate key-scoped aggregates, hourly/daily series and versioned full-day
  cache. Histograms are merged across intervals for P95, never averaged. Cache hit rates
  use sums over inputs with reported reads. Nullable write counters preserve unknowns.
- `pricing.py`: offline OpenAI Standard reference prices. Group by per-request context tier
  and write durations before summing. Apply current overrides after reading cached slices;
  reference USD and savings never enter the token or weekly-points ledger.
- `subscription.py`: read-only allowance polling and local budget policy. Keep just the
  account fingerprint, window timings, used percentages and local cycle ID. The API or Hub
  owns the background poller; requests use the cached window without an upstream lookup.
  Holds pin the rate and cycle alongside the normal lease in one SQLite transaction.
  Weekly units are integer micro-points. Settlement weights ordinary input, cache reads and
  output in cache-read equivalents; raw limits and historical balances are not rescaled.
  Unavailable snapshots fail closed for opted-in keys.
- `cluster.py`: optional authenticated loopback coordinator, remote worker adapter,
  node heartbeat and drain. External routing stays with the existing HTTP health checker.
- `platform_ui.py`: inlined, offline management views and Lucide icons with license notices.
- `usage_ui.py`: standalone key-holder view on the API port. Fetches only the caller's
  quota and usage aggregates. The API or Hub reads the current ledger snapshot without
  admission or subscription sync. Stats use a separate two-query concurrency limit.

- `auth.py`: PKCE login, callback listener, headless manual callback handling, token
  persistence, single-flight refresh, and status.
- `api_keys.py`: application-key metadata in SQLite, recoverable secrets in macOS Keychain or
  Linux user-only files, legacy-key migration, model/reasoning permission policies, lifecycle
  operations, and live request authentication.
- `client.py`: Codex client profile, model discovery, multimodal request conversion, retry,
  incremental SSE iteration, response aggregation, and usage parsing.
- `responses_compat.py`: explicit Responses and Chat Completions capability policy, backend option
  translation, ignored compatibility hints, validation, and invariant-preserving payload merges.
- `transport.py`: shared HTTPS opener with a packaged CA bundle and `SSL_CERT_FILE` override.
- `server.py`: local OpenAI-compatible HTTP facade, live Responses/Chat SSE forwarding,
  per-key model/reasoning authorization, bounded upstream concurrency, and browser-extension
  CORS policy. A caller's session hint or prompt cache key becomes a per-credential HMAC
  UUID on the request-scoped inference client only. No session mapping is persisted.
- `service.py`: shared background API lifecycle, authenticated control probes, and detached
  process management for both CLI and dashboard.
- `settings.py`: shared, permission-restricted defaults for CLI and dashboard entry points.
- `terminal_menu.py`: dependency-free arrow-key selector for interactive CLI configuration.
- `ui.py`: responsive API Console and API Keys views, per-key permission editor, multimodal
  direct/API test workbench, usage metrics, API process management, and dashboard session
  protection.
- `cli.py`: the `csub` entry point with `login`, `status`, `subscription`, `models`, `config`, `keys`, `ask`,
  `serve`, and `ui` commands.

The reusable library is under `src/codex_subscription`. PyInstaller entry points under
`packaging` are intentionally thin so the same modules power source installs and standalone
artifacts. The CLI is installed as an `onedir` runtime behind the lightweight `csub` launcher
to avoid per-command extraction overhead.

The dashboard and `csub start/stop/restart` control the same detached API process. Closing the
dashboard only stops its own HTTP server; `csub serve` remains an explicit foreground debugging
mode.

Service-control routes continue to require the private compatibility/control key. Model routes
authenticate against the shared SQLite key registry, so creating, disabling, or deleting an
application key in the dashboard takes effect without restarting the API process. The registry
stores only SHA-256 fingerprints and metadata; full application secrets are retrieved from the
platform store only for explicit local reveal operations.

For streaming requests, the handler keeps one upstream HTTPS response open and flushes every SSE
event to the loopback client. Closing the downstream iterator closes that upstream response. The
same bounded semaphore covers streaming, non-streaming, and model-list requests so a long-running
stream retains its slot until completion or cancellation.

Both text APIs prepare the same validated arguments for JSON and SSE before admission. Policy
checks, metering and dispatch resolve the same model and effort. Chat messages keep their roles,
order and content parts; never flatten agent policy into an instructions string or synthesize
prompts. Translate named functions, allowed tool subsets and structured output without choosing
tools on behalf of the agent. No implicit summary, verbosity, includes or parallel tool policy.
The separate image-generation endpoint explicitly selects its image tool.

Request handling has four explicit classes: locally consumed envelope fields, supported
backend controls, safe compatibility hints that are ignored and reported in a response header, and
unsupported/unknown fields rejected with a local `400`. Only translated backend controls reach
`client.py`; its merge routine cannot replace model, instructions, input, tools, `store:false`, or
`stream:true`. Upstream authentication and backend failures remain `502` responses.
