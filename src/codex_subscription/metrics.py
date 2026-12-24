"""One metadata-only observation per inference, before public protocol conversion."""

from __future__ import annotations

import re
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any

ROUTES = ("/v1/responses", "/v1/chat/completions", "/v1/images/generations")
OUTCOMES = ("success", "invalid", "denied", "limited", "upstream", "timeout",
            "cancelled", "incomplete", "unavailable", "internal")
WRITE_FIELDS = ("cache_write", "write_30m", "write_12h")


def label(value: object) -> str:
    if (isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_.:/-]{1,100}", value)
            and not value.lower().startswith(("csub_", "sk-", "eyj"))):
        return value
    return ""


def number(value: Any) -> int | None:
    return value if type(value) is int and 0 <= value <= 10**12 else None


@dataclass
class Observation:
    key_id: str
    route: str
    node: str = "local"
    rid: str = field(default_factory=lambda: uuid.uuid4().hex)
    at: float = field(default_factory=time.time)
    model: str = ""
    actual: str = ""
    effort: str = ""
    stream: int = 0
    status: int = 500
    outcome: str = "internal"
    reason: str = ""
    queue_ms: int = 0
    first_ms: int | None = None
    duration_ms: int = 0
    input_tokens: int | None = None
    output_tokens: int | None = None
    cached: int | None = None
    reasoning: int | None = None
    total: int | None = None
    images_in: int = 0
    images_out: int = 0
    rate: float | None = None
    cache_write: int | None = None
    write_30m: int | None = None
    write_12h: int | None = None

    def __post_init__(self) -> None:
        self.start = time.monotonic()
        self.completed = False
        self.admitted = False
        self.limited = False
        self.started = False
        self.quota = None

    def elapsed(self) -> int:
        return round((time.monotonic() - self.start) * 1000)

    def request(self, body: dict, model: str, effort: str) -> None:
        self.model, self.effort = label(model), label(effort)
        self.stream = int(body.get("stream") is True)
        items = body.get("messages") if self.route == ROUTES[1] else body.get("input")
        if isinstance(items, list):
            for item in items:
                if not isinstance(item, dict):
                    continue
                content = item.get("content")
                if isinstance(content, list):
                    self.images_in += sum(
                        isinstance(part, dict) and part.get("type") in ("input_image", "image_url")
                        for part in content
                    )

    def observe(self, event: dict) -> None:
        kind = event.get("type")
        if kind == "response.output_text.delta":
            if self.first_ms is None and event.get("delta"):
                self.first_ms = self.elapsed()
            return
        if kind == "response.output_item.done":
            self.images_out += int(_image(event.get("item")))
            return
        if kind not in ("response.completed", "response.done", "response.failed",
                        "response.incomplete", "error", "response.created"):
            return
        response = event.get("response")
        response = response if isinstance(response, dict) else {}
        self.actual = label(response.get("model")) or self.actual
        if kind == "response.created":
            return
        if kind in ("response.completed", "response.done") and response.get("status") not in (
            "incomplete", "failed", "cancelled"
        ):
            self.completed = True
        else:
            self.outcome = "incomplete" if kind == "response.incomplete" else "upstream"
        output = response.get("output")
        if isinstance(output, list):
            self.images_out = max(self.images_out, sum(_image(item) for item in output))
        usage = response.get("usage")
        if not isinstance(usage, dict):
            return
        self.input_tokens = number(usage.get("input_tokens"))
        self.output_tokens = number(usage.get("output_tokens"))
        self.total = number(usage.get("total_tokens"))
        if self.total is None and self.input_tokens is not None and self.output_tokens is not None:
            self.total = self.input_tokens + self.output_tokens
        inp = usage.get("input_tokens_details")
        out = usage.get("output_tokens_details")
        self._input_details(inp if isinstance(inp, dict) else {})
        if isinstance(out, dict):
            self.reasoning = number(out.get("reasoning_tokens"))
        if self.first_ms is not None and self.output_tokens is not None:
            ms = self.elapsed() - self.first_ms
            if ms > 0:
                self.rate = round(max(0, self.output_tokens - (self.reasoning or 0)) * 1000 / ms, 2)

    def _input_details(self, details: dict) -> None:
        self.cached = number(details.get("cached_tokens"))
        self.cache_write = number(details.get("cache_write_tokens"))
        self.write_30m = self.write_12h = None
        split = details.get("cache_write_tokens_details")
        if isinstance(split, dict):
            short = number(split.get("ttl_30m_tokens"))
            long = number(split.get("ttl_12h_tokens"))
            if short is not None and long is not None and self.cache_write is None:
                self.cache_write = number(short + long)
            # A total without a consistent split is reportable, but cannot be priced.
            if self.cache_write is not None and (short or 0) + (long or 0) == self.cache_write:
                self.write_30m, self.write_12h = short or 0, long or 0
        if self.input_tokens is not None:
            if (self.cached or 0) > self.input_tokens:
                self.cached = None
            if (self.cached or 0) + (self.cache_write or 0) > self.input_tokens:
                self.cache_write = self.write_30m = self.write_12h = None

    def finish(self) -> dict:
        self.duration_ms = self.elapsed()
        if self.outcome == "success" and not self.completed:
            self.outcome = "incomplete"
        return asdict(self)


def _image(item: object) -> bool:
    return (isinstance(item, dict) and item.get("type") == "image_generation_call"
            and item.get("status") in (None, "completed") and bool(item.get("result")))
