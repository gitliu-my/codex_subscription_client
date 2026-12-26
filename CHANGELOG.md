# Changelog

All notable changes are documented here.

## Unreleased

## 0.15.0 - 2026-12-26

- Add a standalone key-holder page at `/v1/usage/view` and authenticated, read-only
  `GET /v1/usage` and `GET /v1/usage/stats`. Show the caller's weekly points, holds,
  resets, raw limits and 1/7/30-day trends by day and model. No inference calls,
  account-wide subscription balances, other keys or request logs. Upgrade the Hub
  before workers and restart the API. Allowlist the three exact paths if proxied.
- Display whole points on both the key-holder and management pages (`<1` for positive
  fractions below one). API responses and settlement keep their original precision.

## 0.14.0 - 2026-12-26

- Restore Codex cache affinity for Responses and Chat Completions (JSON and SSE).
  Scope the upstream session ID to the authenticated key, using a session header or
  prompt cache key. No session hints are recorded in usage logs.
- Weekly points now weight uncached input, cache reads and output separately. Existing
  conversion values are cache-read equivalents per 10,000 local points. Review them
  after upgrading: uncached and output-heavy workloads spend points more quickly.
  Preserve existing charges, reset windows, key limits and raw token counters.
- Show per-million input, cache and output rates in the subscription dashboard.
  Restart both API and dashboard. For optional clusters, upgrade the hub first.

## 0.13.1 - 2026-12-24

- Fix subscription backend rejection of explicit system message items on both text APIs.
  Omit only the optional message type marker, preserving role, order, content and instructions.

## 0.13.0 - 2026-12-24

- Preserve Chat system/developer message order, tool history, raw argument strings and text
  whitespace. Translate explicit tool choice (including named functions and allowed subsets),
  parallelism, strictness, structured output, verbosity, cache key and service tier for JSON and SSE.
- Stop forcing tool selection, parallelism, summary, verbosity or extra includes on text requests.
  Explicitly request encrypted reasoning content or summaries if needed. The debugger opens blank.
- Chat reports ignored sampling/token/cache hints in `X-Csub-Ignored-Request-Fields`. Invalid
  controls and unsupported top-level fields now return 400 rather than being silently discarded.
  Recover completion-only function calls, and report failed or truncated Chat streams as errors.

## 0.12.1 - 2026-12-24

- Stop injecting a command and file-edit prohibition when top-level instructions
  are absent. Preserve caller policies, including Pi-style developer/system input
  messages, and leave tool execution and authorization to the client.

## 0.12.0 - 2026-12-24

- Add daily usage, weighted input cache hit rates, read/write breakdowns and trends
  by application and requested model. Unknown writes remain unset on older rows.
- Include offline OpenAI Standard estimates for 11 models, short/long context tiers,
  cache-write durations and net savings. Existing manual prices take precedence.
  Subscription budgets and token limits are unchanged. Restart both dashboard and
  API after upgrade; for optional clusters upgrade the hub before workers.

## 0.11.1 - 2026-12-24

- Set the default GPT-6.1 Terra conversion to 475 million tokens per 10,000 local
  weekly points. This is a budgeting estimate, not an official plan allowance.
  Saved custom rate tables, prior charges and in-flight reservations are unchanged.

## 0.11.0 - 2026-12-24

- Add a subscription dashboard and `csub subscription [--sync]` with weekly and optional
  five-hour usage windows, configurable model conversion rates and a personal reserve.
- Add opt-in per-key `weekly_points` budgets, tied to the synced weekly window. Preserve
  admission-time rates and cycles across streaming, retries and shared hub settlement.
  Existing keys stay unlimited by default. Restart API, workers and hub before using this feature.

## 0.10.0 - 2026-12-23

- Add `csub --version` for verifying the actual executable after an upgrade.
- Default new configurations to GPT-6 Luna high and support explicit per-account
  model and image capability probes without changing existing user defaults.

- Add local usage, logs, model health, reference prices, per-application token
  budgets, expiration, rate and concurrency limits. Keep the existing counters;
  new inference statistics exclude model discovery and service-control probes.
- Add optional loopback coordinator, worker health checks, drain and shared
  accounting. No automatic enrollment or migration of node credentials.

- Add `POST /v1/images/generations` for single-image Base64 responses via the
  subscription image generation tool, with an endpoint shortcut in the dashboard.

- Distinguish macOS Keychain interaction failures from missing keys and avoid
  exposing security command output in errors.

- Update the model catalog client version to `0.178.0` and support
  `CODEX_SUBSCRIPTION_CLIENT_VERSION` for discovery and inference requests.
- Accept the `persistent` reasoning effort when saving model settings.

## 0.9.1 - 2026-08-16

- Manage a matching macOS `com.gitliu-my.csub-api` LaunchAgent during API start/stop so
  KeepAlive backup hosts do not immediately restart after the dashboard reports success.
- Stop the local API when `csub logout` removes OAuth credentials, and reject dashboard API
  startup when ChatGPT is not logged in.

## 0.9.0 - 2026-08-15

- Add Linux x86_64 standalone builds and a no-sudo installer for `~/.local`.
- Store recoverable application API keys in permission-restricted files on Linux while
  preserving macOS Keychain storage on macOS.
- Add automatic manual OAuth callback handling for headless SSH sessions.
- Add an optional IPv4-only transport mode for hosts with unusable IPv6 routes.
- Add an explicit Responses-to-Codex dialect layer instead of blindly forwarding request fields.
- Accept DSH/OpenAI SDK `max_output_tokens` requests without forwarding the unsupported field,
  expose ignored compatibility hints in an HTTP response header, and keep the limitation honest.
- Pass supported reasoning, tool, text, include, service-tier, and prompt-cache-key controls while
  protecting model/input/storage/streaming invariants; reject unsafe or unknown fields locally.
- Add a Responses max-output-token control to the local API debugger and cover DSH-like streaming
  and non-streaming requests through a fake backend.

## 0.8.0 - 2026-08-05

- Increase the default maximum upstream concurrency from 3 to 10.
- Add independent application API keys with CLI/dashboard lifecycle management, recoverable
  macOS Keychain secrets, SQLite metadata, live enable/disable, and request counters.
- Separate the dashboard into focused API Console, API Debugger, and API Keys views with
  responsive navigation, independent request settings, and clearly read-only endpoint displays.
- Collapse persistent API and ChatGPT sidebar controls into compact state-aware actions, with a
  two-column mobile layout instead of stacked status cards.
- Show the authenticated ChatGPT display name in the sidebar and expose email, raw plan type,
  and account ID in a local hover/click account popover without exposing OAuth credentials.
- Auto-dismiss dashboard validation errors while returning focus to the invalid field, and keep
  the API Debugger header and mode controls visible while the workbench scrolls.
- Add per-key model and reasoning-effort allowlists, filtered model discovery, live `403`
  enforcement for Responses and Chat Completions, and CLI/dashboard policy editors.
- Migrate the existing single local key into a protected default compatibility key so current
  clients and authenticated service controls continue to work.

## 0.7.0 - 2026-07-22

- Forward upstream Responses SSE events as they arrive and convert live text/tool deltas for
  Chat Completions clients.
- Close upstream response streams when downstream clients disconnect.
- Parse and expose upstream token usage in Responses and Chat Completions payloads.
- Forward additional Responses request fields to the subscription backend.
- Serialize OAuth refreshes across concurrent requests and reuse newly refreshed credentials.
- Add a configurable upstream concurrency limit with bounded queueing and `429` responses.
- Add a real streaming toggle to the dashboard workbench for both direct subscription and local
  API tests.
- Show first-token latency, total latency, live/final output speed, and input/output/total token
  usage in the workbench.
- Add optional Responses image generation with quality/size controls and ordered mixed
  text/image rendering, including image downloads.
- Summarize generated-image Base64 data in raw event views to keep the dashboard responsive.

## 0.6.0 - 2026-07-20

- Redesign the local dashboard for wide desktop screens and responsive mobile use.
- Add text and image inputs to the dashboard test workbench.
- Test either the subscription backend directly or the running local API service.
- Test both `/v1/responses` and `/v1/chat/completions` with visible request metadata,
  raw responses, HTTP status, and latency.
- Add regression coverage for multimodal dashboard requests and both compatible API paths.

## 0.5.1 - 2026-07-20

- Bundle and explicitly use a trusted CA certificate store for OAuth and model HTTPS requests.
- Preserve `SSL_CERT_FILE` overrides for private or enterprise certificate authorities.

## 0.5.0 - 2026-07-20

- Rename the terminal command to `csub` without retaining the old command alias.
- Add an arrow-key terminal menu for choosing the default model and reasoning effort.
- Share saved defaults between `config`, `ask`, `serve`, and the macOS dashboard.
- Make terminal API startup reuse the saved port and stable local API key.
- Preserve command-line and environment-variable overrides for automation.
- Reopen an existing legacy dashboard and report unrelated port conflicts without a traceback.
- Install the standalone CLI as an `onedir` runtime for substantially faster startup.
- Show friendly help with no arguments and include the local API state in `csub status`.
- Add a single detached API service controlled by both `csub start/stop/restart` and the UI.
- Keep the API running when the dashboard exits.
- Remove the redundant macOS App launcher in favor of `csub ui`.
- Add Apple Silicon release packaging and automated Homebrew Formula publishing.

## 0.4.0 - 2026-07-18

- Require a local Bearer key for every model API request.
- Generate a random key by default and rotate the legacy predictable dashboard key.
- Restrict CORS to browser extension origins and explicitly configured trusted origins.
- Protect dashboard APIs with a random session cookie, origin checks, and a CSRF header.
- Hide account identifiers and credential paths from dashboard state.
- Add MIT licensing, security and contribution policies, architecture docs, and CI.

## 0.3.0 - 2026-07-17

- Add the standalone macOS app, local dashboard, and external server detection.
