from __future__ import annotations

"""Small local OpenAI-compatible HTTP facade for the subscription client."""

import base64
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
import uuid
from dataclasses import asdict, dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Iterator

from .api_keys import ApiKeyRecord, ApiKeyStore, _fingerprint
from .meter import Meter
from .metrics import Observation, ROUTES
from .auth import CodexOAuthError
from .client import CodexBackendError, CodexResponse, CodexSubscriptionClient
from .cluster import RemoteMeter, configured_meter
from .reports import USAGE_DAYS
from .responses_compat import (
    ignored_fields_header,
    translate_chat_options,
    translate_responses_options,
)
from .settings import DEFAULT_MAX_CONCURRENCY

_SESSION_HEADERS = ("Session-Id", "Session_Id", "X-Session-Id")


@dataclass
class _PreparedRequest:
    """Validate once, then use identical backend arguments for JSON and SSE."""

    client: CodexSubscriptionClient
    arguments: dict[str, Any]
    ignored_fields: tuple[str, ...]
    responses_api: bool
    include_usage: bool

    def complete(self) -> dict[str, Any]:
        result = self.client.create_response(**self.arguments)
        render = _responses_body if self.responses_api else _chat_completion_body
        return render(result, self.client.model)

    def stream(self) -> Iterator[dict[str, Any]]:
        events = self.client.iter_response_events(**self.arguments)
        if self.responses_api:
            yield from events
            return
        try:
            yield from _chat_sse_event_stream(events, self.client.model, self.include_usage)
        finally:
            close = getattr(events, "close", None)
            if callable(close):
                close()


class SubscriptionApi:
    def __init__(self, client: CodexSubscriptionClient, trace: Observation | None = None) -> None:
        self.client = client
        self.trace = trace

    def models(self, api_key: ApiKeyRecord | None = None) -> dict[str, Any]:
        models = self.client.list_models()
        if api_key is not None and api_key.permissions is not None:
            models = [model for model in models if model.slug in api_key.permissions]
        return {
            "object": "list",
            "data": [
                {
                    "id": model.slug,
                    "object": "model",
                    "created": 0,
                    "owned_by": "openai",
                    "metadata": asdict(model),
                }
                for model in models
            ],
        }

    def responses(self, body: dict[str, Any]) -> dict[str, Any]:
        return self.prepare(body, responses_api=True).complete()

    def responses_stream(self, body: dict[str, Any]) -> Iterator[dict[str, Any]]:
        return self.prepare(body, responses_api=True).stream()

    def chat_completions(self, body: dict[str, Any]) -> dict[str, Any]:
        return self.prepare(body, responses_api=False).complete()

    def chat_completions_stream(self, body: dict[str, Any]) -> Iterator[dict[str, Any]]:
        return self.prepare(body, responses_api=False).stream()

    def generate_image(self, body: dict[str, Any]) -> dict[str, Any]:
        tool = _image_generation_tool(body)
        model, effort = _requested_model_effort(
            body, self.client.model, self.client.reasoning_effort, responses_api=False
        )
        result = self._request_client(model, effort).create_response(
            input_items=_normalize_responses_input(body["prompt"]),
            tools=[tool],
            extra_body={
                "tool_choice": {"type": "image_generation"},
                "parallel_tool_calls": False,
            },
        )
        return _image_generation_body(result, tool["output_format"])

    def prepare(
        self, body: dict[str, Any], *, responses_api: bool, session_id: uuid.UUID | None = None
    ) -> _PreparedRequest:
        if responses_api:
            options = translate_responses_options(body)
            items = _normalize_responses_input(body.get("input"))
            tools = _normalize_responses_tools(body.get("tools"))
            instructions = body.get("instructions")
        else:
            options = translate_chat_options(body)
            items = _chat_messages_to_input(body.get("messages"))
            tools = _normalize_chat_tools(body.get("tools"))
            instructions = None
            _validate_chat_choice(options.backend_options.get("tool_choice"), tools)

        model, effort = _requested_model_effort(
            body, self.client.model, self.client.reasoning_effort, responses_api=responses_api
        )
        return _PreparedRequest(
            client=self._request_client(model, effort, session_id),
            arguments={
                "input_items": items, "tools": tools,
                "instructions": instructions, "extra_body": options.backend_options,
            },
            ignored_fields=options.ignored_fields,
            responses_api=responses_api,
            include_usage=not responses_api and (
                (body.get("stream_options") or {}).get("include_usage") is True
            ),
        )

    def _request_client(
        self, model: str, effort: str, session_id: uuid.UUID | None = None
    ) -> CodexSubscriptionClient:
        return CodexSubscriptionClient(
            model=model,
            reasoning_effort=effort,
            timeout_seconds=self.client.timeout_seconds,
            allow_login=self.client.allow_login,
            auth=self.client.auth,
            backend_url=self.client.backend_url,
            models_url=self.client.models_url,
            client_profile=self.client.client_profile,
            event_observer=self.trace.observe if self.trace else None,
            session_id=session_id,
        )


class SubscriptionApiServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(
        self,
        address: tuple[str, int],
        client: CodexSubscriptionClient,
        api_key: str | None = None,
        api_keys: ApiKeyStore | None = None,
        allowed_origins: tuple[str, ...] | None = None,
        max_concurrency: int | None = None,
        queue_timeout_seconds: float = 30,
        meter: Meter | RemoteMeter | None = None,
    ) -> None:
        if address[0] not in {"127.0.0.1", "localhost"}:
            raise ValueError("Local API may only bind to 127.0.0.1 or localhost")
        if api_key is not None and len(api_key) < 24:
            raise ValueError("Local API key must contain at least 24 characters")
        effective_max_concurrency = (
            int(
                os.environ.get(
                    "CODEX_SUBSCRIPTION_MAX_CONCURRENCY",
                    str(DEFAULT_MAX_CONCURRENCY),
                )
            )
            if max_concurrency is None
            else max_concurrency
        )
        if effective_max_concurrency < 1:
            raise ValueError("Max concurrency must be at least 1")
        if queue_timeout_seconds < 0:
            raise ValueError("Queue timeout may not be negative")
        super().__init__(address, SubscriptionApiHandler)
        self.api = SubscriptionApi(client)
        self.api_key = api_key or secrets.token_urlsafe(32)
        self.api_keys = api_keys or _SingleApiKeyAuthenticator(self.api_key)
        self.allowed_origins = allowed_origins or _configured_allowed_origins()
        self.max_concurrency = effective_max_concurrency
        self.queue_timeout_seconds = queue_timeout_seconds
        self.request_slots = threading.BoundedSemaphore(effective_max_concurrency)
        self.meter = meter or (Meter(api_keys, client) if api_keys else None)
        self.node = getattr(self.meter, "node", "local")
        self._started = time.monotonic()
        self._lock = threading.Lock()
        self.waiting = self.active = 0
        if self.meter and self.node != "local":
            self.meter.start_heartbeat(self.snapshot)

    def snapshot(self) -> dict:
        with self._lock:
            return dict(active=self.active, waiting=self.waiting, capacity=self.max_concurrency,
                        healthy=self.node == "local" or self.meter.healthy(),
                        uptime=int(time.monotonic() - self._started), node=self.node,
                        dropped=self.meter.dropped if self.meter else 0)

    def server_close(self) -> None:
        super().server_close()
        if self.meter:
            self.meter.close()


class SubscriptionApiHandler(BaseHTTPRequestHandler):
    server: SubscriptionApiServer
    trace: Observation | None = None

    def do_OPTIONS(self) -> None:  # noqa: N802
        if self.headers.get("Origin") and not self._allowed_cors_origin():
            self._error(403, "Origin is not allowed")
            return
        self.send_response(204)
        self._cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/v1/usage/view":
            self._usage_view()
            return
        if self.path == "/health":
            if self.server.node != "local" and not self.server.meter.healthy():
                self._json(503, {"status": "unavailable"})
                return
            self._json(200, {"status": "ok"})
            return
        if not self._authorized():
            return
        path, _, query = self.path.partition("?")
        if path in ("/v1/usage", "/v1/usage/stats"):
            days = None
            if path == "/v1/usage/stats":
                choices = {f"days={d}": d for d in USAGE_DAYS}
                days = choices.get(query or "days=7")
                if days is None:
                    self._error(400, "Expected only days=1, days=7 or days=30")
                    return
            elif query:
                self._error(400, "Usage does not accept query parameters")
                return
            if not self.server.meter:
                self._error(503, "Usage service unavailable")
                return
            try:
                data = self.server.meter.usage(self._authenticated_api_key, days)
            except (OSError, sqlite3.Error):
                self._error(503, "Usage service unavailable")
                return
            self._json(200, data)
            return
        if self.path == "/__csub/status":
            self._json(200, {"status": "running", "pid": os.getpid(),
                             "weekly_budgets": True, "weighted_weekly": True,
                             **self.server.snapshot()})
            return
        if self.path == "/v1/models":
            self._call(
                lambda: self.server.api.models(
                    getattr(self, "_authenticated_api_key", None)
                )
            )
            return
        self._error(404, "Not found")

    def _usage_view(self) -> None:
        from .usage_ui import USAGE_HTML
        nonce = secrets.token_hex(16)
        page = USAGE_HTML.replace("__NONCE__", nonce).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; connect-src 'self'; frame-ancestors 'none'; "
                         f"base-uri 'none'; form-action 'none'; script-src 'nonce-{nonce}'; "
                         f"style-src 'nonce-{nonce}'")
        self.send_header("Content-Length", str(len(page)))
        self.end_headers()
        self.wfile.write(page)

    def do_POST(self) -> None:  # noqa: N802
        if self.path in ROUTES and self.server.meter:
            self.trace = Observation("", self.path, self.server.node)
        try:
            self._post()
        except (BrokenPipeError, ConnectionResetError):
            if self.trace:
                self.trace.outcome = "cancelled"
        finally:
            if self.trace:
                self.server.meter.finish(self.trace)

    def _post(self) -> None:
        if not self._authorized():
            return
        if self.path == "/__csub/stop":
            self._json(200, {"status": "stopping"})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            self._error(400, str(exc))
            return

        api = self.server.api
        if self.trace:
            self.trace.request(body, *_requested_model_effort(
                body, api.client.model, api.client.reasoning_effort,
                responses_api=self.path == "/v1/responses",
            ))
            api = SubscriptionApi(api.client, self.trace)
        if self.path in ("/v1/responses", "/v1/chat/completions"):
            responses_api = self.path == "/v1/responses"
            if not self._policy_authorized(body, responses_api=responses_api):
                return
            try:
                request = api.prepare(body, responses_api=responses_api,
                                      session_id=self._session_id(body))
            except ValueError as exc:
                self._error(400, str(exc))
                return
            ignored = ignored_fields_header(request.ignored_fields)
            headers = {"X-Csub-Ignored-Request-Fields": ignored} if ignored else None
            if body.get("stream") is True:
                self._stream(request.stream, response_headers=headers)
            else:
                self._call(request.complete, response_headers=headers)
            return
        if self.path == "/v1/images/generations":
            if self._policy_authorized(body, responses_api=False):
                self._call(lambda: api.generate_image(body))
            return
        self._error(404, "Not found")

    def _call(
        self,
        operation: Any,
        response_headers: dict[str, str] | None = None,
    ) -> None:
        if not self._acquire_request_slot():
            return
        try:
            result = operation()
        except (CodexOAuthError, CodexBackendError, ValueError) as exc:
            upstream_error = isinstance(exc, (CodexOAuthError, CodexBackendError))
            self._mark_failure(exc)
            self._error(502 if upstream_error else 400, str(exc))
            return
        else:
            self._json(200, result, response_headers=response_headers)
        finally:
            self._release_slot()

    def _stream(
        self,
        operation: Callable[[], Iterator[dict[str, Any]]],
        response_headers: dict[str, str] | None = None,
    ) -> None:
        if not self._acquire_request_slot():
            return
        events: Iterator[dict[str, Any]] | None = None
        started = False
        try:
            events = operation()
            first = next(events)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("X-Accel-Buffering", "no")
            for name, value in (response_headers or {}).items():
                self.send_header(name, value)
            self._cors_headers()
            self.end_headers()
            started = True
            self._write_sse_event(first)
            for event in events:
                self._write_sse_event(event)
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
        except StopIteration:
            if not started:
                self._error(502, "Codex backend returned an empty event stream")
        except (BrokenPipeError, ConnectionResetError):
            if self.trace:
                self.trace.outcome = "cancelled"
            return
        except (CodexOAuthError, CodexBackendError, ValueError) as exc:
            self._mark_failure(exc)
            if not started:
                upstream_error = isinstance(exc, (CodexOAuthError, CodexBackendError))
                self._error(502 if upstream_error else 400, str(exc))
            else:
                try:
                    self._write_sse_event(
                        {
                            "type": "error",
                            "error": {
                                "message": str(exc),
                                "type": "codex_subscription_error",
                            },
                        }
                    )
                except (BrokenPipeError, ConnectionResetError):
                    pass
        finally:
            try:
                if events is not None:
                    close = getattr(events, "close", None)
                    if callable(close):
                        close()
            finally:
                self._release_slot()

    def _mark_failure(self, exc: Exception) -> None:
        if not self.trace:
            return
        if isinstance(exc, ValueError):
            self.trace.outcome = "invalid"
            self.trace.started = False
        elif isinstance(exc.__cause__, TimeoutError) or "timed out" in str(exc).lower():
            self.trace.outcome = "timeout"
        else:
            self.trace.outcome = "upstream"
            if isinstance(exc, CodexOAuthError):
                self.trace.reason = "oauth"
            elif "HTTP " in str(exc):
                code = str(exc).partition("HTTP ")[2][:3]
                if code.isdigit():
                    self.trace.reason = "backend_" + code

    def _release_slot(self) -> None:
        self.server.request_slots.release()
        with self.server._lock:
            self.server.active -= 1

    def _acquire_request_slot(self) -> bool:
        if self.trace:
            try:
                limit = self.server.meter.admit(self._authenticated_api_key, self.trace)
            except (sqlite3.Error, OSError):
                self._error(503, "Accounting service unavailable")
                return False
            if limit:
                self.trace.reason = limit
                if limit == "subscription_unavailable":
                    self._error(503, "Weekly subscription window unavailable")
                    return False
                if self.trace.quota:
                    self._json(429, {"error": {
                        "type": "rate_limit_error", "code": limit,
                        "message": f"Subscription quota reached: {limit}",
                        **self.trace.quota,
                    }})
                    return False
                self._error(403 if limit in ("expired", "revoked") else 429,
                            f"API key limit reached: {limit}")
                return False
        started = time.monotonic()
        with self.server._lock:
            self.server.waiting += 1
        acquired = self.server.request_slots.acquire(
            timeout=self.server.queue_timeout_seconds
        )
        with self.server._lock:
            self.server.waiting -= 1
            self.server.active += int(acquired)
        if self.trace:
            self.trace.queue_ms = round((time.monotonic() - started) * 1000)
            self.trace.started = acquired
            if not acquired:
                self.trace.reason = "capacity"
        if not acquired:
            self._error(
                429,
                f"Local concurrency limit reached ({self.server.max_concurrency})",
            )
        return acquired

    def _write_sse_event(self, event: dict[str, Any]) -> None:
        payload = f"data: {json.dumps(event, ensure_ascii=False)}\n\n".encode(
            "utf-8"
        )
        self.wfile.write(payload)
        self.wfile.flush()

    def _authorized(self) -> bool:
        self._authenticated_api_key = None
        provided = self.headers.get("Authorization", "")
        if provided.startswith("Bearer "):
            token = provided.removeprefix("Bearer ")
            if not token.isascii():
                self._error(401, "Invalid local API key")
                return False
            if self.path.startswith("/__csub/"):
                if secrets.compare_digest(token, self.server.api_key):
                    return True
            else:
                try:
                    if self.server.meter:
                        record = self.server.meter.lookup(_fingerprint(token))
                    else:
                        record = self.server.api_keys.authenticate(token)
                except (sqlite3.Error, OSError):
                    self._error(503, "Authentication service unavailable")
                    return False
                if record is not None:
                    if self.trace:
                        self.trace.key_id = record.id
                    if record.limits.get("expires_at", float("inf")) <= time.time():
                        if self.trace:
                            self.trace.reason = "expired"
                        self._error(403, "API key expired")
                        return False
                    self._authenticated_api_key = record
                    return True
        self._error(401, "Invalid local API key")
        return False

    def _session_id(self, body: dict[str, Any]) -> uuid.UUID | None:
        # ChatGPT routes cache reads by session-id, independently of prompt_cache_key.
        hints = (self.headers.get(name, "").strip() for name in _SESSION_HEADERS)
        hint = next(filter(None, hints), body.get("prompt_cache_key"))
        if not isinstance(hint, str) or not hint.strip():
            return None
        # Scope affinity to the authenticated credential, even in single-key mode.
        # Never forward the incoming header or reuse a per-request ID as a session.
        key = self.headers["Authorization"].removeprefix("Bearer ").encode("ascii")
        digest = hmac.digest(key, b"csub-session-v1\0" + hint.encode("utf-8"), "sha256")
        return uuid.UUID(bytes=digest[:16], version=4)

    def _policy_authorized(
        self,
        body: dict[str, Any],
        *,
        responses_api: bool,
    ) -> bool:
        record = getattr(self, "_authenticated_api_key", None)
        if record is None or record.permissions is None:
            return True
        model, effort = _requested_model_effort(
            body,
            self.server.api.client.model,
            self.server.api.client.reasoning_effort,
            responses_api=responses_api,
        )
        if record.allows(model, effort):
            return True
        if model not in record.permissions:
            message = f"API key is not allowed to access model {model}"
        else:
            message = (
                f"API key is not allowed to use reasoning effort {effort} "
                f"with model {model}"
            )
        self._error(403, message)
        return False

    def _read_json(self) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("Invalid Content-Length") from exc
        if length <= 0 or length > 20 * 1024 * 1024:
            raise ValueError("Request body must be between 1 byte and 20 MiB")
        try:
            value = json.loads(self.rfile.read(length))
        except json.JSONDecodeError as exc:
            raise ValueError("Request body must be valid JSON") from exc
        if not isinstance(value, dict):
            raise ValueError("Request body must be a JSON object")
        return value

    def _json(
        self,
        status: int,
        body: dict[str, Any],
        response_headers: dict[str, str] | None = None,
    ) -> None:
        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for name, value in (response_headers or {}).items():
            self.send_header(name, value)
        self._cors_headers()
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def send_response(self, code: int, message: str | None = None) -> None:
        super().send_response(code, message)
        if self.trace:
            self.trace.status = code
            if self.trace.outcome == "internal":
                self.trace.outcome = {
                    200: "success", 400: "invalid", 401: "denied", 403: "denied",
                    429: "limited", 502: "upstream", 503: "unavailable",
                }.get(code, "internal")
            self.send_header("X-Request-ID", self.trace.rid)

    def _error(self, status: int, message: str) -> None:
        self._json(
            status,
            {
                "error": {
                    "message": message,
                    "type": (
                        "invalid_request_error"
                        if status == 400
                        else "codex_subscription_error"
                    ),
                    "code": None,
                }
            },
        )

    def log_message(self, format: str, *args: object) -> None:
        return

    def _cors_headers(self) -> None:
        origin = self._allowed_cors_origin()
        if origin:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Headers",
                         ", ".join(("Authorization", "Content-Type", *_SESSION_HEADERS)))
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header(
            "Access-Control-Expose-Headers", "X-Csub-Ignored-Request-Fields, X-Request-ID"
        )

    def _allowed_cors_origin(self) -> str | None:
        origin = self.headers.get("Origin")
        if not origin:
            return None
        if origin in self.server.allowed_origins:
            return origin
        extension_prefixes = (
            "chrome-extension://",
            "moz-extension://",
            "safari-web-extension://",
        )
        if origin.startswith(extension_prefixes):
            remainder = origin.split("://", 1)[1]
            if remainder and all(character not in remainder for character in "/?#"):
                return origin
        return None


def serve(
    host: str = "127.0.0.1",
    port: int = 8317,
    api_key: str | None = None,
    client: CodexSubscriptionClient | None = None,
    show_api_key: bool = True,
    max_concurrency: int | None = None,
) -> None:
    if host not in {"127.0.0.1", "localhost"}:
        raise ValueError("Local API may only bind to 127.0.0.1 or localhost")
    effective_api_key = (
        api_key or os.environ.get("CODEX_SUBSCRIPTION_API_KEY") or secrets.token_urlsafe(32)
    )
    api_keys = ApiKeyStore()
    api_keys.ensure_legacy_key(effective_api_key)
    client = client or CodexSubscriptionClient()
    server = SubscriptionApiServer(
        (host, port),
        client,
        api_key=effective_api_key,
        api_keys=api_keys,
        max_concurrency=max_concurrency,
        meter=configured_meter(),
    )
    print(f"Codex subscription API listening on http://{host}:{port}")
    if show_api_key:
        print(f"Local API key: {effective_api_key}")
    try:
        server.serve_forever()
    finally:
        server.server_close()


def _configured_allowed_origins() -> tuple[str, ...]:
    value = os.environ.get("CODEX_SUBSCRIPTION_ALLOWED_ORIGINS", "")
    return tuple(origin.strip() for origin in value.split(",") if origin.strip())


class _SingleApiKeyAuthenticator:
    """Compatibility adapter for embedded servers that pass one key directly."""

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def authenticate(self, secret: str) -> ApiKeyRecord | None:
        if not secrets.compare_digest(secret, self.api_key):
            return None
        return ApiKeyRecord(
            id="legacy",
            name="Legacy API Key",
            prefix="legacy",
            enabled=True,
            is_system=True,
            permissions=None,
            created_at="",
            updated_at="",
            last_used_at=None,
            request_count=0,
        )


def _requested_model_effort(
    body: dict[str, Any],
    default_model: str,
    default_effort: str,
    *,
    responses_api: bool,
) -> tuple[str, str]:
    model = _optional_string(body.get("model")) or default_model
    effort = default_effort
    if responses_api:
        reasoning = body.get("reasoning")
        if isinstance(reasoning, dict):
            effort = _optional_string(reasoning.get("effort")) or effort
    else:
        effort = _optional_string(body.get("reasoning_effort")) or effort
    return model, effort


def _image_generation_tool(body: dict[str, Any]) -> dict[str, Any]:
    """Allow only options supported by the single-image Responses adapter."""
    allowed = {
        "prompt", "model", "reasoning_effort", "n", "stream", "response_format",
        "quality", "size", "output_format", "background", "output_compression",
    }
    unknown = sorted(set(body) - allowed)
    if unknown:
        raise ValueError(f"Unsupported image parameter(s): {', '.join(unknown)}")
    for key in ("prompt", "model", "reasoning_effort"):
        if key != "prompt" and body.get(key) is None:
            continue
        value = body.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{key} must be a non-empty string")
    count = body.get("n")
    if count is not None and (type(count) is not int or count != 1):
        raise ValueError("Only n=1 is supported")
    if body.get("stream") is not None and body["stream"] is not False:
        raise ValueError("Image streaming is not supported")
    if body.get("response_format") not in (None, "b64_json"):
        raise ValueError("Only response_format=b64_json is supported")

    tool: dict[str, Any] = {"type": "image_generation", "output_format": "png"}
    for name, choices in (
        ("size", ("auto", "1024x1024", "1536x1024", "1024x1536")),
        ("quality", ("auto", "low", "medium", "high")),
        ("output_format", ("png", "jpeg", "webp")),
        ("background", ("auto", "opaque", "transparent")),
    ):
        value = body.get(name)
        if value is not None:
            if value not in choices:
                raise ValueError(f"{name} must be one of {', '.join(choices)}")
            tool[name] = value
    if tool["output_format"] == "jpeg" and tool.get("background") == "transparent":
        raise ValueError("Transparent backgrounds require png or webp")
    compression = body.get("output_compression")
    if compression is not None:
        if tool["output_format"] == "png":
            raise ValueError("output_compression requires jpeg or webp")
        if type(compression) is not int or not 0 <= compression <= 100:
            raise ValueError("output_compression must be an integer from 0 to 100")
        tool["output_compression"] = compression
    return tool


def _image_generation_body(result: CodexResponse, output_format: str) -> dict[str, Any]:
    for item in result.output_items:
        if item.get("type") != "image_generation_call":
            continue
        if item.get("status") not in (None, "completed"):
            continue
        encoded = item.get("result")
        if not isinstance(encoded, str) or not encoded:
            continue
        try:
            image = base64.b64decode(encoded, validate=True)
        except ValueError as exc:
            raise CodexBackendError("Invalid base64 in generated image") from exc
        if not (
            (output_format == "png" and image.startswith(b"\x89PNG\r\n\x1a\n"))
            or (output_format == "jpeg" and image.startswith(b"\xff\xd8\xff"))
            or (output_format == "webp" and image[:4] == b"RIFF" and image[8:12] == b"WEBP")
        ):
            raise CodexBackendError(f"Expected a {output_format} image from the backend")
        data = {"b64_json": encoded}
        if isinstance(item.get("revised_prompt"), str):
            data["revised_prompt"] = item["revised_prompt"]
        return {"created": int(time.time()), "data": [data]}
    raise CodexBackendError("The backend returned no completed image")


def _normalize_responses_input(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, str):
        return [
            {
                "type": "message",
                "role": "user",
                "content": [{"type": "input_text", "text": value}],
            }
        ]
    if isinstance(value, list) and all(isinstance(item, dict) for item in value):
        return value
    raise ValueError("input must be a string or an array of Responses input items")


def _normalize_responses_tools(value: Any) -> list[dict[str, Any]] | None:
    if value is None:
        return None
    if isinstance(value, list) and all(isinstance(item, dict) for item in value):
        return value
    raise ValueError("tools must be an array")


def _normalize_chat_tools(value: Any) -> list[dict[str, Any]] | None:
    if value is None:
        return None
    if not isinstance(value, list):
        raise ValueError("tools must be an array")
    normalized: list[dict[str, Any]] = []
    for item in value:
        if not isinstance(item, dict) or item.get("type") != "function":
            raise ValueError("only function tools are supported")
        function = item.get("function")
        if not isinstance(function, dict) or not _optional_string(function.get("name")):
            raise ValueError("function tool is missing function.name")
        if set(item) != {"type", "function"} or set(function) - {
            "name", "description", "parameters", "strict"
        }:
            raise ValueError("unsupported function tool field")
        if function.get("strict") is not None and not isinstance(function["strict"], bool):
            raise ValueError("function.strict must be a boolean")
        if function.get("description") is not None and not isinstance(function["description"], str):
            raise ValueError("function.description must be a string")
        if function.get("parameters") is not None and not isinstance(function["parameters"], dict):
            raise ValueError("function.parameters must be an object")
        # Chat defaults to non-strict schemas, unlike Responses.
        tool = {
            "type": "function", "name": function["name"], "strict": function.get("strict") is True,
        }
        for key in ("description", "parameters"):
            if function.get(key) is not None:
                tool[key] = function[key]
        normalized.append(tool)
    return normalized


def _validate_chat_choice(choice: Any, tools: list[dict[str, Any]] | None) -> None:
    if choice == "required" and not tools:
        raise ValueError("tool_choice required needs at least one function")
    if isinstance(choice, dict):
        names = {tool["name"] for tool in tools or []}
        selected = choice["tools"] if choice["type"] == "allowed_tools" else [choice]
        if any(tool["name"] not in names for tool in selected):
            raise ValueError("tool_choice refers to a function not declared in tools")


def _chat_messages_to_input(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise ValueError("messages must be an array")
    input_items: list[dict[str, Any]] = []
    for message in value:
        if not isinstance(message, dict):
            raise ValueError("each message must be an object")
        role = message.get("role")
        if message.get("function_call") is not None:
            raise ValueError("legacy function_call is unsupported; use tool_calls")
        if role == "tool":
            call_id = _optional_string(message.get("tool_call_id"))
            if not call_id:
                raise ValueError("tool message is missing tool_call_id")
            output = message.get("content")
            if isinstance(output, list):
                output = _chat_content(output, role)
            elif not isinstance(output, str):
                raise ValueError("tool content must be text or an array of text parts")
            input_items.append(
                {
                    "type": "function_call_output",
                    "call_id": call_id,
                    "output": output,
                }
            )
            continue
        if role not in ("user", "assistant", "system", "developer"):
            raise ValueError(f"unsupported message role: {role}")
        content = _chat_content(message.get("content"), role)
        if content:
            input_items.append({"type": "message", "role": role, "content": content})
        elif role != "assistant":
            raise ValueError(f"{role} message is missing content")
        if message.get("tool_calls") is not None:
            if role != "assistant" or not isinstance(message["tool_calls"], list):
                raise ValueError("tool_calls must be an assistant array")
            for tool_call in message["tool_calls"]:
                if not isinstance(tool_call, dict) or tool_call.get("type", "function") != "function":
                    raise ValueError("only function tool_calls are supported")
                function = tool_call.get("function")
                if (not isinstance(function, dict) or not _optional_string(tool_call.get("id"))
                        or not _optional_string(function.get("name"))
                        or not isinstance(function.get("arguments"), str)):
                    raise ValueError("tool_calls require id, function.name and string arguments")
                input_items.append(
                    {
                        "type": "function_call",
                        "call_id": tool_call["id"],
                        "name": function["name"],
                        "arguments": function["arguments"],
                    }
                )
    return input_items


def _chat_content(value: Any, role: str) -> list[dict[str, Any]]:
    text_type = "output_text" if role == "assistant" else "input_text"
    if isinstance(value, str):
        return [{"type": text_type, "text": value}]
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError("message content must be text or an array")
    content: list[dict[str, Any]] = []
    for item in value:
        if not isinstance(item, dict):
            raise ValueError("message content item must be an object")
        if item.get("type") == "text":
            if not isinstance(item.get("text"), str):
                raise ValueError("message text must be a string")
            content.append({"type": text_type, "text": item["text"]})
        elif item.get("type") == "image_url" and role == "user":
            image_url = item.get("image_url")
            if isinstance(image_url, dict):
                url = image_url.get("url")
                detail = image_url.get("detail", "auto")
            else:
                url = image_url
                detail = "auto"
            if not isinstance(url, str):
                raise ValueError("image_url content is missing a URL")
            content.append({"type": "input_image", "image_url": url, "detail": detail})
        else:
            raise ValueError(f"unsupported message content type: {item.get('type')}")
    return content


def _responses_body(result: CodexResponse, model: str) -> dict[str, Any]:
    return {
        "id": result.response_id or f"resp_{uuid.uuid4().hex}",
        "object": "response",
        "created_at": int(time.time()),
        "status": "completed",
        "model": model,
        "output": result.output_items,
        "output_text": result.text,
        "error": None,
        "incomplete_details": None,
        "usage": result.usage,
    }


def _chat_completion_body(result: CodexResponse, model: str) -> dict[str, Any]:
    tool_calls = [
        {
            "id": call.call_id,
            "type": "function",
            "function": {
                "name": call.name,
                "arguments": (call.raw_arguments if call.raw_arguments is not None
                              else json.dumps(call.arguments, ensure_ascii=False)),
            },
        }
        for call in result.tool_calls
    ]
    message: dict[str, Any] = {"role": "assistant", "content": result.text or None}
    if tool_calls:
        message["tool_calls"] = tool_calls
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": message,
                "finish_reason": "tool_calls" if tool_calls else "stop",
            }
        ],
        "usage": _chat_usage(result.usage),
    }


def _chat_events_with_final_calls(
    events: Iterator[dict[str, Any]],
) -> Iterator[dict[str, Any]]:
    # Some upstreams only supply the completed calls in response.output. Feed
    # them through the same call-id/index deduplication as regular done events.
    for event in events:
        if event.get("type") in ("response.completed", "response.done"):
            response = event.get("response")
            output = response.get("output") if isinstance(response, dict) else None
            if isinstance(output, list):
                for index, item in enumerate(output):
                    if isinstance(item, dict) and item.get("type") == "function_call":
                        yield {"type": "response.output_item.done", "output_index": index, "item": item}
        yield event


def _chat_sse_event_stream(
    events: Iterator[dict[str, Any]], model: str, include_usage: bool
) -> Iterator[dict[str, Any]]:
    completion_id = f"chatcmpl-{uuid.uuid4().hex}"
    created = int(time.time())
    base = {
        "id": completion_id,
        "object": "chat.completion.chunk",
        "created": created,
        "model": model,
    }
    tool_indexes: dict[str, int] = {}
    announced: set[int] = set()
    streamed_arguments: set[int] = set()
    had_tool_calls = False

    for number, event in enumerate(_chat_events_with_final_calls(events)):
        event_type = event.get("type")
        if event_type in ("error", "response.failed", "response.incomplete"):
            raise CodexBackendError(f"Codex backend stream: {event_type}")
        if number == 0:
            yield _chat_stream_chunk(base, {"role": "assistant"})
        if event_type == "response.output_text.delta" and isinstance(
            event.get("delta"), str
        ):
            yield _chat_stream_chunk(base, {"content": event["delta"]})
            continue

        if event_type in {"response.output_item.added", "response.output_item.done"}:
            item = event.get("item")
            if not isinstance(item, dict) or item.get("type") != "function_call":
                continue
            had_tool_calls = True
            call_id = str(item.get("call_id") or item.get("id") or "")
            output_index = event.get("output_index")
            keys = [call_id] if call_id else []
            if isinstance(output_index, int):
                keys.append(f"output:{output_index}")
            index = next(
                (tool_indexes[key] for key in keys if key in tool_indexes),
                len(set(tool_indexes.values())),
            )
            for key in keys:
                tool_indexes[key] = index
            if index not in announced:
                announced.add(index)
                yield _chat_stream_chunk(
                    base,
                    {
                        "tool_calls": [
                            {
                                "index": index,
                                "id": call_id,
                                "type": "function",
                                "function": {
                                    "name": str(item.get("name") or ""),
                                    "arguments": "",
                                },
                            }
                        ]
                    },
                )
            arguments = item.get("arguments")
            if (
                event_type == "response.output_item.done"
                and isinstance(arguments, str)
                and arguments
                and index not in streamed_arguments
            ):
                yield _chat_tool_arguments_chunk(base, index, arguments)
                streamed_arguments.add(index)
            continue

        if event_type == "response.function_call_arguments.delta" and isinstance(
            event.get("delta"), str
        ):
            had_tool_calls = True
            output_index = event.get("output_index")
            key = f"output:{output_index}" if isinstance(output_index, int) else ""
            index = tool_indexes.get(key, len(set(tool_indexes.values())))
            if key:
                tool_indexes[key] = index
            yield _chat_tool_arguments_chunk(base, index, event["delta"])
            streamed_arguments.add(index)
            continue

        if event_type in {"response.completed", "response.done"}:
            response = event.get("response")
            usage = response.get("usage") if isinstance(response, dict) else None
            yield _chat_stream_chunk(
                base,
                {},
                finish_reason="tool_calls" if had_tool_calls else "stop",
            )
            if include_usage and isinstance(usage, dict):
                usage_chunk = dict(base)
                usage_chunk["choices"] = []
                usage_chunk["usage"] = _chat_usage(usage)
                yield usage_chunk
            return

    raise CodexBackendError("Codex backend returned an incomplete event stream")


def _chat_stream_chunk(
    base: dict[str, Any],
    delta: dict[str, Any],
    finish_reason: str | None = None,
) -> dict[str, Any]:
    chunk = dict(base)
    chunk["choices"] = [
        {"index": 0, "delta": delta, "finish_reason": finish_reason}
    ]
    return chunk


def _chat_tool_arguments_chunk(
    base: dict[str, Any], index: int, arguments: str
) -> dict[str, Any]:
    return _chat_stream_chunk(
        base,
        {
            "tool_calls": [
                {"index": index, "function": {"arguments": arguments}}
            ]
        },
    )


def _chat_usage(usage: dict[str, Any] | None) -> dict[str, Any] | None:
    if usage is None:
        return None
    result: dict[str, Any] = {
        "prompt_tokens": usage.get("input_tokens", usage.get("prompt_tokens", 0)),
        "completion_tokens": usage.get(
            "output_tokens", usage.get("completion_tokens", 0)
        ),
        "total_tokens": usage.get("total_tokens", 0),
    }
    if isinstance(usage.get("input_tokens_details"), dict):
        result["prompt_tokens_details"] = usage["input_tokens_details"]
    if isinstance(usage.get("output_tokens_details"), dict):
        result["completion_tokens_details"] = usage["output_tokens_details"]
    return result


def _optional_string(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None
