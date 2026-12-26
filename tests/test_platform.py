from __future__ import annotations

import http.client
import json
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from codex_subscription.api_keys import ApiKeyStore, MemorySecretStore
from codex_subscription.client import CodexBackendError, CodexSubscriptionClient
from codex_subscription.cluster import HubServer, RemoteMeter, _validate_event
from codex_subscription.meter import SCHEMA, Meter, balances, periods
from codex_subscription.metrics import Observation, ROUTES
from codex_subscription.reports import Reports
from codex_subscription.server import SubscriptionApiHandler, SubscriptionApiServer
from codex_subscription.subscription import Subscription
from codex_subscription.ui import DashboardController, DashboardServer


def events(client, payload):
    yield {"type": "response.created", "response": {"id": "ignored"}}
    yield {"type": "response.output_text.delta", "delta": "private-response"}
    yield {
        "type": "response.completed",
        "response": {
            "model": "resolved",
            "usage": {
                "input_tokens": 11, "output_tokens": 5, "total_tokens": 16,
                "input_tokens_details": {
                    "cached_tokens": 8, "cache_write_tokens": 3,
                    "cache_write_tokens_details": {"ttl_30m_tokens": 1, "ttl_12h_tokens": 2},
                },
                "output_tokens_details": {"reasoning_tokens": 3},
            },
        },
    }


def eventually(check):
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(.02)
    raise AssertionError("Condition was not met before the deadline")


class PlatformTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.keys = ApiKeyStore(self.root / "test.db", MemorySecretStore())
        self.key, self.secret = self.keys.create("test")
        self.report = Reports(self.keys)
        mock = patch.object(CodexSubscriptionClient, "_stream_authenticated", events)
        mock.start()
        self.addCleanup(mock.stop)

    def start(self, server):
        thread = threading.Thread(target=server.serve_forever, args=(.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server

    def api(self, meter=None):
        client = CodexSubscriptionClient(allow_login=False, model="demo", reasoning_effort="low")
        return self.start(SubscriptionApiServer(
            ("127.0.0.1", 0), client, api_keys=self.keys, max_concurrency=2,
            queue_timeout_seconds=.01, meter=meter,
        ))

    def post(self, api, body=None, path=ROUTES[0], key=None, headers=None):
        data = {"input": "private-prompt"} if body is None else body
        conn = http.client.HTTPConnection("127.0.0.1", api.server_port, timeout=3)
        try:
            conn.request("POST", path, json.dumps(data),
                         {"Authorization": "Bearer " + (key or self.secret), **(headers or {})})
            response = conn.getresponse()
            return response.status, response.read(), response.getheader("X-Request-ID")
        finally:
            conn.close()

    def rows(self, count):
        eventually(lambda: self.report.query({})["summary"]["requests"] >= count)
        return self.report.query({"logs": True})["logs"]

    def usage(self, api, path="/v1/usage", *, key=None, status=200):
        headers = {} if key == "" else {"Authorization": "Bearer " + (key or self.secret)}
        conn = http.client.HTTPConnection("127.0.0.1", api.server_port, timeout=3)
        try:
            conn.request("GET", path, headers=headers)
            response = conn.getresponse()
            self.assertEqual(response.status, status)
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            self.assertIsNone(response.getheader("X-Request-ID"))
            return json.loads(response.read())
        finally:
            conn.close()

    def test_usage_is_authenticated_and_cannot_select_another_key(self):
        api = self.api(Meter(self.keys))
        _, other = self.keys.create("private-label")
        self.keys.set_limits(self.key.id, {"total": 10, "reserve": 1})
        self.assertEqual(self.post(api)[0], 200)
        self.rows(1)
        for path in ("/v1/usage", "/v1/usage/stats"):
            for key in ("", "not-the-key"):
                self.usage(api, path, key=key, status=401)
            for query in ("?key_id=" + self.key.id, "?logs=true", "?key=dummy"):
                self.usage(api, path + query, key=other, status=400)
            payload = json.dumps(self.usage(api, path, key=other))
            for private in (self.secret, other, self.key.id, "private-label", "private-prompt",
                            "private-response", "demo", '"keys"', '"logs"', '"node"', '"prices"'):
                self.assertNotIn(private, payload)
        for path in ("/v1/usage?days=1", "/v1/usage/stats?days=2",
                     "/v1/usage/stats?days=7&days=1", "/v1/usage/stats?days=7&key_id=test"):
            self.usage(api, path, status=400)
        result = self.usage(api, key=other)
        self.assertIsNone(result["weekly"])
        self.assertIsNone(result["limits"]["total"]["limit"])
        self.assertEqual(result["limits"]["total"]["used"], 0)
        self.assertEqual(self.usage(api, "/v1/usage/stats", key=other)["summary"]["requests"], 0)
        self.assertEqual(self.usage(api)["reason"], "total")
        self.keys.set_limits(self.key.id, {"expires_at": int(time.time())-1})
        self.usage(api, status=403)
        self.keys.set_enabled(self.key.id, False)
        self.usage(api, "/v1/usage/stats", status=401)
        self.assertEqual(self.keys.get(self.key.id).request_count, 1)
        self.assertEqual(self.report.query({})["summary"]["requests"], 1)

    def test_usage_view_is_only_a_static_shell(self):
        api = self.api(Meter(self.keys))
        conn = http.client.HTTPConnection("127.0.0.1", api.server_port, timeout=3)
        try:
            conn.request("GET", "/v1/usage/view")
            response = conn.getresponse()
            html = response.read().decode()
            self.assertEqual(response.status, 200)
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            policy = response.getheader("Content-Security-Policy")
            self.assertIn("frame-ancestors 'none'", policy)
            self.assertIn("connect-src 'self'", policy)
            self.assertIn("form-action 'none'", policy)
            self.assertIn('nonce="' + policy.split("script-src 'nonce-")[1].split("'")[0] + '"', html)
            self.assertIn('type="password"', html)
            self.assertIn('Authorization:', html)
            for private in (self.key.id, self.secret, api.api_key, "localStorage", "sessionStorage",
                            "innerHTML", "/__csub/", "管理页面", "/api/keys"):
                self.assertNotIn(private, html)
        finally:
            conn.close()
        self.usage(api, "/v1/usage/view?key=dummy", key="", status=401)

    def test_usage_queries_do_not_compete_with_inference_slots(self):
        api = self.api(Meter(self.keys))
        with api.meter._stats_slots, api.meter._stats_slots:
            self.usage(api, "/v1/usage/stats", status=503)
            self.assertEqual(self.usage(api)["status"], "available")
            self.assertEqual(self.post(api)[0], 200)
        self.rows(1)
        with api.request_slots, api.request_slots:
            self.assertEqual(self.usage(api, "/v1/usage/stats")["summary"]["tokens"], 16)
            self.assertEqual(self.usage(api)["limits"]["total"]["used"], 16)
        self.assertEqual(self.keys.get(self.key.id).request_count, 1)

    def test_usage_without_accounting_has_no_fallback(self):
        api = self.start(SubscriptionApiServer(("127.0.0.1", 0),
                         CodexSubscriptionClient(allow_login=False), api_key=self.secret))
        self.usage(api, status=503)
        self.usage(api, "/v1/usage/stats", status=503)

    def test_usage_utc_resets_and_unlimited_key(self):
        api = self.api(Meter(self.keys))
        midnight = int(datetime(2030, 1, 1, tzinfo=timezone.utc).timestamp())
        self.keys.set_limits(self.key.id, {"rpm": 10, "daily": 500, "monthly": 900,
                                          "expires_at": midnight + 300})
        with patch("time.time", return_value=midnight-5):
            data = self.usage(api)
        self.assertEqual(data["expires_at"], midnight + 300)
        self.assertEqual(data["status"], "available")
        for limit in ("rpm", "tpm", "daily", "monthly"):
            self.assertEqual(data["limits"][limit]["resets_at"], midnight)
        self.assertEqual(data["limits"]["daily"]["remaining"], 500)
        self.assertIsNone(data["limits"]["total"]["resets_at"])
        self.assertIsNone(data["limits"]["tpm"]["remaining"])

    def test_usage_stats_weighted_cache_missing_data_and_late_events(self):
        api = self.api(Meter(self.keys))
        today = int(time.time() // 86400) * 86400
        self.record_usage(today - 86400 * 7, 1000, 1000, model="outside")
        self.record_usage(today - 86401, 100, 90, model="first")
        self.record_usage(today - 1, 900, 0, model="second")
        stats = self.usage(api, "/v1/usage/stats")
        self.assertEqual(len(stats["daily"]), 7)
        self.assertEqual([r["tokens"] for r in stats["daily"][-3:]], [110, 910, 0])
        self.assertEqual(stats["summary"]["hit_rate"], 9)
        self.assertEqual(stats["summary"]["non_cached"], 910)
        self.assertEqual(stats["summary"]["success_rate"], 100)
        self.assertEqual(stats["summary"]["reasoning"], 8)
        self.assertEqual([r["model"] for r in stats["by_model"]], ["second", "first"])
        self.record_usage(today - 100, 500, None, model="third")
        data = self.usage(api, "/v1/usage/stats?days=7")
        self.assertEqual(data["summary"]["hit_rate"], 9)
        self.assertEqual(data["summary"]["tokens"], 1530)
        self.assertIsNone(data["by_model"][1]["cached"])
        self.assertEqual(self.usage(api, "/v1/usage/stats?days=30")["summary"]["tokens"], 2540)
        empty = self.usage(api, "/v1/usage/stats?days=1")["summary"]
        self.assertEqual(empty["requests"], 0)
        for name in ("hit_rate", "success_rate", "first_ms", "cache_write", "reasoning"):
            self.assertIsNone(empty[name])

    def test_session_affinity_is_stable_across_routes_but_isolated_per_key(self):
        api = self.api()
        _, other = self.keys.create("other")
        seen = []

        def capture(client, payload):
            seen.append((client.session_id, payload.get("prompt_cache_key")))
            yield from events(client, payload)

        def call(headers, cache=None, secret=None, chat=False, stream=False):
            data = {"messages": [{"role": "user", "content": "hi"}]} if chat else {"input": "hi"}
            if cache is not None:
                data["prompt_cache_key"] = cache
            status, _, _ = self.post(api, dict(data, stream=stream), ROUTES[int(chat)], secret, headers)
            self.assertEqual(status, 200)
            sid, value = seen[-1]
            self.assertEqual(value, cache)
            return sid

        with patch.object(CodexSubscriptionClient, "_stream_authenticated", capture):
            sid = call({}, "private-session")
            self.assertIsNotNone(sid)
            self.assertEqual(call({"session_id": "private-session"}, chat=True, stream=True), sid)
            self.assertEqual(call({"X-Session-Id": "private-session"}, stream=True), sid)
            self.assertEqual(call({"Session-Id": "private-session", "session_id": "other"},
                                  "fallback", chat=True), sid)
            self.assertNotEqual(call({}, "private-session", other), sid)
            self.assertNotEqual(call({}, "another-session"), sid)
            self.assertIsNone(call({"X-Client-Request-Id": "private-session"}))
            self.assertIsNone(api.api.client.session_id)
        self.rows(7)
        for path in self.root.glob("test.db*"):
            content = path.read_bytes()
            self.assertNotIn(b"private-session", content)
            self.assertNotIn(str(sid).encode(), content)

    def test_concurrent_sessions_do_not_mutate_shared_client(self):
        api = self.api()
        barrier = threading.Barrier(2)
        seen = []

        def capture(client, payload):
            barrier.wait(timeout=2)
            seen.append((payload["prompt_cache_key"], client.session_id))
            yield from events(client, payload)

        def call(session):
            return self.post(api, {"input": "hello", "prompt_cache_key": session})[0]

        with patch.object(CodexSubscriptionClient, "_stream_authenticated", capture), \
             ThreadPoolExecutor(2) as pool:
            for sessions in (["a", "b"], ["b", "a"]):
                self.assertEqual(list(pool.map(call, sessions)), [200, 200])
        self.assertEqual(len(set(seen)), 2)
        self.assertEqual(len({sid for _, sid in seen if sid}), 2)
        self.assertIsNone(api.api.client.session_id)

    def test_reports_count_inference_only_and_keep_content_private(self):
        api = self.api()
        for stream in (True, False):
            for route in ROUTES[:2]:
                data = ({"input": "private-prompt"} if route == ROUTES[0]
                        else {"messages": [{"role": "user", "content": "private-prompt"}]})
                code, response, rid = self.post(api, dict(data, stream=stream), route)
                self.assertEqual(code, 200)
                self.assertTrue(rid)
                if stream and route == ROUTES[1]:
                    self.assertNotIn(b"usage", response)
        rows = self.rows(4)
        self.assertEqual(len(rows), 4)
        for row in rows:
            self.assertEqual(row["actual"], "resolved")
            self.assertEqual(row["total"], 16)
            self.assertIsNotNone(row["first_ms"])
            self.assertEqual(row["outcome"], "success")
        report = self.report.query({})
        self.assertEqual(report["summary"]["tokens"], 64)
        self.assertEqual(report["summary"]["cached"], 32)
        self.assertEqual(report["summary"]["cache_write"], 12)
        self.assertEqual(report["summary"]["non_cached"], 12)
        self.assertAlmostEqual(report["summary"]["hit_rate"], 800 / 11)
        self.assertEqual(report["by_key"][0]["write_30m"], 4)
        self.assertEqual(report["by_model"][0]["write_12h"], 8)
        self.assertEqual(rows[0]["cache_write"], 3)
        self.assertEqual(report["summary"]["reasoning"], 12)
        self.assertEqual(report["by_key"][0]["success"], 4)
        self.assertEqual(report["by_model"][0]["name"], "demo")
        self.assertEqual(sum(r["tokens"] for r in report["series"]), 64)
        for path in self.root.glob("test.db*"):
            data = path.read_bytes()
            for private in (b"private-prompt", b"private-response", self.secret.encode()):
                self.assertNotIn(private, data)

    def test_images_and_missing_usage(self):
        api = self.api()
        def images(client, payload):
            item = {"type": "image_generation_call", "result": "iVBORw0KGgo="}
            yield {"type": "response.output_item.done", "item": item}
            yield {"type": "response.completed", "response": {"output": [item]}}
        with patch.object(CodexSubscriptionClient, "_stream_authenticated", images):
            self.assertEqual(self.post(api, {"prompt": "private"}, ROUTES[2])[0], 200)
            data = {"input": [{"role": "user", "content": [
                {"type": "input_image", "image_url": "private"}]}]}
            self.assertEqual(self.post(api, data)[0], 200)
        self.rows(2)
        summary = self.report.query({})["summary"]
        self.assertEqual(summary["missing"], 2)
        self.assertEqual(summary["images_out"], 2)
        self.assertEqual(summary["images_in"], 1)

    def test_rejections_do_not_count_as_model_success_or_consume_tokens(self):
        api = self.api()
        self.assertEqual(self.post(api, key="invalid")[0], 401)
        self.assertEqual(self.post(api, {"unsupported": 1})[0], 400)
        with api.request_slots, api.request_slots:
            self.assertEqual(self.post(api)[0], 429)
        self.keys.set_permissions(self.key.id, {"other": ["low"]})
        self.assertEqual(self.post(api)[0], 403)
        self.rows(4)
        s = self.report.query({})["summary"]
        self.assertEqual((s["success"], s["attempts"], s["tokens"], s["limited"]), (0, 0, 0, 1))
        self.assertEqual(self.report.query({"key_id": self.key.id})["summary"]["requests"], 3)
        self.assertEqual(api.snapshot()["active"], 0)

    def test_upstream_timeout_http_error_and_broken_stream(self):
        api = self.api()
        def failure(client, payload):
            raise CodexBackendError("HTTP 503: private backend message")
        def broken(client, payload):
            yield {"type": "response.created"}
            raise CodexBackendError("timed out")
        def truncated(client, payload):
            yield {"type": "response.created"}
        for fake, status in ((failure, 502), (broken, 200), (truncated, 200)):
            with patch.object(CodexSubscriptionClient, "_stream_authenticated", fake):
                self.assertEqual(self.post(api, {"input": "ok", "stream": True})[0], status)
        rows = self.rows(3)
        self.assertEqual({r["outcome"] for r in rows}, {"timeout", "incomplete", "upstream"})
        self.assertNotIn("private backend message", str(rows))
        self.assertIn("backend_503", str(rows))

    def test_disconnect_and_no_usage_reservation(self):
        self.keys.set_limits(self.key.id, {"daily": 50, "reserve": 12})
        api = self.api()
        with patch.object(SubscriptionApiHandler, "_write_sse_event", side_effect=BrokenPipeError):
            self.post(api, {"input": "ok", "stream": True})
        self.assertEqual(self.rows(1)[0]["outcome"], "cancelled")
        usage = self.report.limits()[self.key.id]
        self.assertEqual(usage["concurrency"], 0)
        self.assertEqual((usage["daily"], usage["estimated"]), (12, 12))

    def test_limits_live_policy_and_clear(self):
        api = self.api()
        for name in ("daily", "monthly", "total", "tpm", "rpm"):
            with self.subTest(name=name):
                rec, secret = self.keys.create("app-" + name)
                self.keys.set_limits(rec.id, {name: 1})
                self.assertEqual(self.post(api, key=secret)[0], 200)
                self.assertEqual(self.post(api, key=secret)[0], 429)
                eventually(lambda: self.report.limits()[rec.id]["total"] == 16)
                self.keys.set_limits(rec.id, {})
                self.assertEqual(self.post(api, key=secret)[0], 200)
        self.keys.set_limits(self.key.id, {"expires_at": int(time.time())-1})
        self.assertEqual(self.post(api)[0], 403)
        self.assertIsNone(self.keys.authenticate(self.secret))
        self.keys.set_limits(self.key.id, {})
        self.keys.set_enabled(self.key.id, False)
        self.assertEqual(self.post(api)[0], 401)

    def test_invalid_limits_and_legacy(self):
        for value in (None, {"rpm": 0}, {"total": True}, {"tpm": 1.1},
                      {"concurrency": -1}, {"unknown": 1}, {"expires_at": 10**14}):
            with self.assertRaises(ValueError):
                self.keys.set_limits(self.key.id, value)
        legacy = self.keys.ensure_legacy_key("test-compatibility-key-123456789")
        with self.assertRaises(ValueError):
            self.keys.set_limits(legacy.id, {"rpm": 2})

    def test_atomic_reservations_idempotent_settlement_and_reopen(self):
        key = self.keys.set_limits(self.key.id, {"total": 32, "reserve": 16})
        meter = Meter(self.keys)
        self.addCleanup(meter.close)
        obs = [Observation(key.id, ROUTES[0]) for _ in range(12)]
        with ThreadPoolExecutor(12) as executor:
            reasons = list(executor.map(lambda item: meter.admit(key, item), obs))
        self.assertEqual(reasons.count(""), 2)
        for t in obs:
            if t.admitted:
                t.total = 17
                meter.finish(t)
                meter.finish(t)
        self.assertEqual(self.report.limits()[key.id]["total"], 34)
        self.assertEqual(len(self.rows(2)), 2)
        another = Meter(self.keys)
        self.addCleanup(another.close)
        self.assertEqual(another.admit(key, Observation(key.id, ROUTES[0])), "total")

    def test_quota_periods_and_pruning(self):
        now = 1704067199
        self.assertNotEqual(periods(now)["monthly"], periods(now+1)["monthly"])
        self.assertNotEqual(periods(now)["rpm"], periods(now+1)["rpm"])
        with self.keys._connection() as db:
            obs = Observation(self.key.id, ROUTES[0], at=now, total=42)
            Meter._save(db, obs.finish(), True, False, True)
            rollover = balances(db, self.key.id, now+1)
            for quota in ("daily", "monthly", "tpm", "rpm"):
                self.assertEqual(rollover[quota], 0)
            Meter._prune(db, now + 91*86400)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM requests").fetchone()[0], 0)
            self.assertEqual(balances(db, self.key.id, now+91*86400)["total"], 42)

    def test_report_pagination_price_and_invalid_filter(self):
        api = self.api()
        for _ in range(29):
            self.post(api)
        self.rows(29)
        self.assertTrue(self.report.query({"logs": True})["more"])
        self.assertEqual(len(self.report.query({"logs": True, "page": 1})["logs"]), 4)
        for invalid in ({"start": 0}, {"page": -1}, {"model": "invalid filter"}):
            with self.assertRaises(ValueError):
                self.report.query(invalid)
        self.report.price({"model": "demo", "input": 1, "output": 3, "cached": .25})
        self.assertEqual(self.report.query({})["prices"]["demo"]["output"], 3)
        self.report.price({"model": "demo", "remove": True})
        self.assertFalse(self.report.query({})["prices"])

    def record_usage(self, at, input_tokens, cached, *, model="gpt-6.3-astra", **details):
        obs = Observation(self.key.id, ROUTES[0], at=at, model=model, outcome="success")
        obs.observe({"type": "response.completed", "response": {"usage": {
            "input_tokens": input_tokens, "output_tokens": 10,
            "input_tokens_details": {"cached_tokens": cached, **details},
            "output_tokens_details": {"reasoning_tokens": 4},
        }}})
        with self.keys._connection() as db:
            Meter._save(db, obs.finish(), True, False, True)

    def test_day_boundaries_weighted_hits_and_unknown_reads(self):
        midnight = int(time.time() // 86400) * 86400 - 28800
        self.record_usage(midnight - 1, 100, 90)
        self.record_usage(midnight, 900, 0)
        self.record_usage(midnight + 10, 500, None)
        data = self.report.query({"start": midnight-600, "end": midnight+600, "offset": 28800})
        self.assertEqual(data["step"], 3600)
        self.assertEqual([r["bucket"] for r in data["daily"]], [midnight, midnight-86400])
        self.assertEqual([r["hit_rate"] for r in data["daily"]], [0, 90])
        self.assertEqual([r["hit_rate"] for r in data["series"]], [90, 0])
        for r in (data["summary"], data["by_key"][0], data["by_model"][0]):
            self.assertEqual(r["hit_rate"], 9)
            self.assertEqual(r["non_cached"], 910)
            self.assertEqual(r["input_tokens"], 1500)
            self.assertEqual(r["tokens"], 1530)
            self.assertEqual(r["priced_tokens"], 1020)
            self.assertEqual((r["read_samples"], r["write_samples"]), (2, 0))
        empty = self.report.query({"model": "unused"})["summary"]
        self.assertIsNone(empty["hit_rate"])
        self.assertIsNone(empty["cost_usd"])

    def test_standard_price_by_request_context_write_duration_and_overrides(self):
        day = (int(time.time() // 86400) - 1) * 86400
        args = {"start": day, "end": day + 86400}
        self.record_usage(day, 272000, 200000, cache_write_tokens=3000,
                          cache_write_tokens_details={"ttl_30m_tokens": 1000, "ttl_12h_tokens": 2000})
        self.record_usage(day+1, 272001, 270000)
        self.record_usage(day+2, 5, 0, model="gpt-reserve")
        data = self.report.query(args)
        expected = (69000*8 + 200000*.4 + 1000*10 + 2000*20 + 10*40
                    + 2001*16 + 270000*.8 + 10*60) / 1e6
        for row in (data["summary"], data["by_key"][0], data["by_model"][0], data["daily"][0]):
            self.assertAlmostEqual(row["cost_usd"], expected)
            self.assertAlmostEqual(row["savings_usd"], (272000*8+272001*16+1000)/1e6-expected)
            self.assertEqual(row["priced_tokens"], 544021)
        self.assertIsNone(data["by_model"][1]["cost_usd"])
        custom = {"model": "gpt-6.3-astra", "input": 1, "output": 2, "cached": .1}
        self.report.price(custom)
        self.assertEqual(self.report.query(args)["summary"]["priced_tokens"], 272011)
        self.report.price(dict(custom, write_30m=1.25, write_12h=2.5))
        self.assertAlmostEqual(self.report.query(args)["summary"]["cost_usd"],
                               (71001 + 47000 + 40 + 1250 + 5000)/1e6)
        self.report.price({"model": custom["model"], "remove": True})
        self.assertAlmostEqual(self.report.query(args)["summary"]["cost_usd"], expected)
        with self.assertRaises(ValueError):
            self.report.price(dict(custom, write_30m=-1))

    def test_partial_write_pricing_excludes_only_unpriced_requests(self):
        now = time.time()
        for duration in ("ttl_30m_tokens", "ttl_12h_tokens"):
            self.record_usage(now, 100, 50, cache_write_tokens=50,
                              cache_write_tokens_details={duration: 50})
        self.report.price({"model": "gpt-6.3-astra", "input": 1, "output": 5,
                           "cached": .1, "write_30m": 2})
        s = self.report.query({})["summary"]
        self.assertEqual((s["tokens"], s["priced_tokens"]), (220, 110))
        self.assertAlmostEqual(s["cost_usd"], .000155)

    def test_incomplete_writes_do_not_get_a_guessed_rate(self):
        now = time.time()
        self.record_usage(now-2, 500, 250, cache_write_tokens=100)
        self.record_usage(now-1, 500, 250, cache_write_tokens=50,
                          cache_write_tokens_details={"ttl_30m_tokens": 30, "ttl_12h_tokens": 50})
        self.record_usage(now, 500, 250,
                          cache_write_tokens_details={"ttl_30m_tokens": 0, "ttl_12h_tokens": 250})
        summary = self.report.query({})["summary"]
        self.assertEqual(summary["cache_write"], 400)
        self.assertEqual(summary["priced_tokens"], 510)
        self.assertAlmostEqual(summary["cost_usd"], (250*.4+250*20+10*40)/1e6)
        self.assertLess(summary["savings_usd"], 0)

    def test_legacy_database_and_hub_event_keep_missing_writes_unknown(self):
        old = ApiKeyStore(self.root / "legacy.db", MemorySecretStore())
        with old._connection() as db:
            db.executescript(SCHEMA)
            db.execute("INSERT INTO prices VALUES ('old', 1, 3, .5)")
            db.execute("INSERT INTO requests (rid,at,model,input_tokens,cached,output_tokens,total) "
                       "VALUES ('old',?,'old',100,40,10,110)", (time.time(),))
        for _ in range(2):
            report = Reports(old)
            summary = report.query({})["summary"]
            self.assertEqual(summary["write_samples"], 0)
            self.assertAlmostEqual(summary["cost_usd"], .00011)
            self.assertIsNone(report.query({"logs": True})["logs"][0]["cache_write"])
        event = Observation("", ROUTES[0], node="test").finish()
        for name in ("cache_write", "write_30m", "write_12h"):
            del event[name]
        _validate_event(event, "test")
        self.assertIsNone(event["cache_write"])
        with self.assertRaises(ValueError):
            _validate_event(dict(event, write_12h=-1), "test")

    def test_daily_cache_late_events_and_weighted_p95(self):
        today = int(time.time() // 86400) * 86400
        args = {"start": today-3*86400, "end": today}
        with self.keys._connection() as db:
            for i in range(20):
                obs = Observation(self.key.id, ROUTES[0], at=today-90000,
                                  first_ms=20, model="example", total=5)
                Meter._save(db, obs.finish(), True, False, True)
        self.assertEqual(self.report.query(args)["summary"]["tokens"], 100)
        with self.keys._connection() as db:
            obs = Observation(self.key.id, ROUTES[0], at=today-50, first_ms=900, total=50)
            Meter._save(db, obs.finish(), True, False, True)
        data = self.report.query(args)
        self.assertEqual(data["summary"]["p95"], 20)
        self.assertEqual(data["summary"]["tokens"], 150)
        self.assertEqual(self.report.query(dict(args, model="example"))["summary"]["tokens"], 100)

    def test_custom_debug_key_never_in_request_or_report(self):
        api = self.api()
        ctrl = DashboardController(self.root / "settings.json", self.keys)
        ctrl.config.update(port=api.server_port, api_key=api.api_key)
        for stream in (True, False):
            params = dict(mode="local_api", api_format="responses", text="hello",
                          model="demo", reasoning_effort="low", test_key=self.secret)
            data = list(ctrl.test_stream(params)) if stream else ctrl.test(params)
            self.assertNotIn(self.secret, str(data))
        rows = self.rows(2)
        self.assertNotIn(self.secret, str(rows))
        self.assertEqual({r["key_id"] for r in rows}, {self.key.id})

    def test_saturated_meter_never_blocks_unlimited_calls(self):
        api = self.api()
        import queue
        with patch.object(api.meter.events, "put_nowait", side_effect=queue.Full):
            self.assertEqual(self.post(api)[0], 200)
            eventually(lambda: api.snapshot()["dropped"] == 1)
        self.assertEqual(self.report.query({})["summary"]["requests"], 0)

    def test_missing_usage_and_http_errors_have_different_quota_effects(self):
        self.keys.set_limits(self.key.id, {"monthly": 1200})
        api = self.api()
        def fail(client, payload):
            raise CodexBackendError("HTTP 503: unavailable")
        with patch.object(CodexSubscriptionClient, "_stream_authenticated", fail):
            self.assertEqual(self.post(api)[0], 502)
        self.rows(1)
        self.assertEqual(self.report.limits()[self.key.id]["monthly"], 0)

    def test_dashboard_session_required_and_no_control_secret(self):
        ctrl = DashboardController(self.root / "settings.json", self.keys)
        dash = self.start(DashboardServer(("127.0.0.1", 0), ctrl))
        with patch("codex_subscription.ui.probe_api") as probe:
            probe.return_value.runtime = {}
            self.assertNotIn("api_key", ctrl.state()["config"])
        for path in ("reports", "keys/limits", "nodes", "prices", "verify",
                     "subscription/sync", "subscription/policy"):
            conn = http.client.HTTPConnection("127.0.0.1", dash.server_port)
            try:
                conn.request("POST", "/api/" + path, "{}")
                self.assertEqual(conn.getresponse().status, 401)
            finally:
                conn.close()

    def cluster(self):
        token = "test-hub-" + "a" * 32
        hub = self.start(HubServer(0, self.keys, token))
        nodes = [self.api(RemoteMeter(hub.server_port, name, token)) for name in ("main", "backup")]
        eventually(lambda: all(n.meter.healthy() for n in nodes))
        return hub, *nodes

    def weekly(self, meter):
        self.keys.set_limits(self.key.id, {"weekly_points": 100, "reserve": 1})
        client = Mock()
        client.auth.status.return_value.account_id = "test"
        meter.subscription = sub = Subscription(self.keys, client)
        sub.configure({"floor": 0, "rates": {"demo": 100000, "*": 1000000}})
        sub.record(sub.owner(), {"rate_limit": {"secondary_window": {
            "limit_window_seconds": 604800, "used_percent": 2, "reset_at": int(time.time())+3600,
        }}}, time.time())
        return sub

    def test_weekly_stream_and_http_limits(self):
        api = self.api(Meter(self.keys))
        self.keys.set_limits(self.key.id, {"weekly_points": 3})
        self.assertEqual(self.post(api)[0], 503)
        sub = self.weekly(api.meter)
        self.assertEqual(self.post(api, {"input": "hello", "stream": True})[0], 200)
        body = {"messages": [{"role": "user", "content": "hello"}]}
        self.assertEqual(self.post(api, body, ROUTES[1])[0], 200)
        # Each request: (3 * 20 + 8 + 5 * 100) * 10000 / 100000 = 56.8 points.
        eventually(lambda: sub.view()["usage"][self.key.id]["spent"] == 113.6)
        with patch.object(CodexSubscriptionClient, "_stream_authenticated") as upstream:
            for path, payload in zip(ROUTES, ({"input": "hello"}, body, {"prompt": "hello"})):
                status, raw, _ = self.post(api, payload, path)
                self.assertEqual(status, 429)
                error = json.loads(raw)["error"]
                self.assertEqual(error["code"], "weekly_points")
                self.assertEqual(error["remaining_points"], 0)
                self.assertEqual(error["resets_at"], sub.view()["resets"])
            upstream.assert_not_called()
        self.assertEqual(sub.view()["usage"][self.key.id]["spent"], 113.6)

    def test_usage_weekly_hold_exhaustion_and_reset(self):
        api = self.api(Meter(self.keys))
        sub = self.weekly(api.meter)
        obs = Observation(self.key.id, ROUTES[0], model="demo")
        self.assertEqual(api.meter.admit(self.keys.get(self.key.id), obs), "")
        hold = self.usage(api)
        self.assertEqual(hold["limits"]["concurrency"]["used"], 1)
        self.assertEqual(hold["weekly"], dict(limit_points=100, used_points=0,
                         reserved_points=2, estimated_points=0, remaining_points=98,
                         resets_at=sub.view()["resets"]))
        obs.started = True
        api.meter.finish(obs)
        self.assertEqual(self.usage(api)["weekly"]["estimated_points"], 2)
        for status in (200, 200, 429):
            self.assertEqual(self.post(api)[0], status)
        self.rows(4)
        quota = self.usage(api)
        self.assertEqual((quota["reason"], quota["status"]), ("weekly_points", "limited"))
        self.assertEqual(quota["weekly"]["used_points"], 115.6)
        self.assertEqual(quota["weekly"]["reserved_points"], 0)
        self.assertEqual(quota["weekly"]["remaining_points"], 0)
        stats = self.usage(api, "/v1/usage/stats")["summary"]
        self.assertEqual((stats["requests"], stats["limited"], stats["tokens"]), (4, 1, 32))
        self.assertEqual(stats["cache_write"], 6)
        new_reset = int(time.time()) + 86400
        sub.record(sub.owner(), {"rate_limit": {"primary_window": {
            "limit_window_seconds": 604800, "used_percent": 0, "reset_at": new_reset,
        }}}, time.time())
        reset = self.usage(api)["weekly"]
        self.assertEqual((reset["remaining_points"], reset["resets_at"]), (100, new_reset))
        self.assertEqual(self.usage(api, "/v1/usage/stats")["summary"], stats)

    def test_usage_unavailable_budget_is_not_unlimited(self):
        api = self.api(Meter(self.keys))
        self.keys.set_limits(self.key.id, {"weekly_points": 100})
        unavailable = self.usage(api)
        self.assertEqual(unavailable["status"], "unavailable")
        self.assertIsNone(unavailable["weekly"]["remaining_points"])
        sub = self.weekly(api.meter)
        sub.configure({"floor": 99, "rates": {"*": 100000}})
        paused = self.usage(api)
        self.assertEqual(paused["reason"], "temporarily_unavailable")
        self.assertEqual(paused["weekly"]["remaining_points"], 100)
        self.assertFalse({"owner", "floor", "short_used", "rates", "usage"} & paused.keys())
        with patch("time.time", return_value=time.time()+901):
            stale = self.usage(api)
        self.assertEqual(stale["status"], "unavailable")
        self.assertEqual(stale["weekly"], unavailable["weekly"])
        self.assertGreater(stale["limits"]["rpm"]["resets_at"], paused["limits"]["rpm"]["resets_at"])
        sub.client.auth.get_access_token.assert_not_called()

    def test_dashboard_blocks_weekly_settings_on_old_api(self):
        ctrl = DashboardController(self.root / "settings.json", self.keys)
        body = {"id": self.key.id, "limits": {"weekly_points": 5000, "daily": 1000}}
        with patch("codex_subscription.ui.probe_api") as probe:
            probe.return_value.state = "running"
            probe.return_value.runtime = {}
            with self.assertRaises(ValueError):
                ctrl.set_key_limits(body)
            self.assertEqual(self.keys.get(self.key.id).limits, {})
            probe.return_value.runtime = {"weekly_budgets": True}
            self.assertEqual(ctrl.set_key_limits(body)["limits"], body["limits"])

    def test_weekly_shared_hub_accounts_for_model_weight(self):
        hub, a, b = self.cluster()
        sub = self.weekly(hub.meter)
        self.assertEqual(self.post(a)[0], 200)
        self.assertEqual(self.post(b)[0], 200)
        eventually(lambda: sub.view()["usage"][self.key.id]["spent"] == 113.6)
        status, raw, _ = self.post(a)
        self.assertEqual(status, 429)
        self.assertEqual(json.loads(raw)["error"]["code"], "weekly_points")
        self.rows(3)
        self.assertEqual(self.usage(b)["weekly"]["used_points"], 113.6)
        self.assertEqual(self.usage(a, "/v1/usage/stats")["summary"]["tokens"], 32)
        _, other = self.keys.create("another")
        self.assertEqual(self.usage(b, "/v1/usage/stats", key=other)["summary"]["requests"], 0)

    def test_shared_allowance_primary_to_backup_and_hub_outage(self):
        hub, a, b = self.cluster()
        self.keys.set_limits(self.key.id, {"total": 32, "reserve": 16})
        self.assertEqual(self.post(a)[0], 200)
        self.assertEqual(self.post(b)[0], 200)
        self.rows(2)
        self.assertEqual(self.post(b)[0], 429)
        self.rows(3)
        data = self.report.query({})
        self.assertEqual(data["summary"]["tokens"], 32)
        self.assertEqual({r["name"] for r in data["by_node"]}, {"main", "backup"})
        self.assertEqual(len(data["nodes"]), 2)
        wrong = RemoteMeter(hub.server_port, "bad", "x"*32)
        with self.assertRaises(OSError):
            wrong.lookup("not-a-key")
        hub.shutdown()
        hub.server_close()
        self.assertEqual(self.post(b)[0], 503)

    def test_concurrent_nodes_and_drain(self):
        hub, a, b = self.cluster()
        self.keys.set_limits(self.key.id, {"concurrency": 1})
        started, release = threading.Event(), threading.Event()
        def blocking(client, payload):
            started.set()
            release.wait(3)
            yield from events(client, payload)
        with patch.object(CodexSubscriptionClient, "_stream_authenticated", blocking):
            with ThreadPoolExecutor(1) as pool:
                call = pool.submit(self.post, a)
                self.assertTrue(started.wait(2))
                try:
                    self.assertEqual(self.post(b)[0], 429)
                    self.assertEqual(a.snapshot()["active"], 1)
                finally:
                    release.set()
                self.assertEqual(call.result()[0], 200)
        self.rows(2)
        self.report.drain({"name": "main", "drain": True})
        self.assertTrue(hub.meter.heartbeat("main", a.snapshot()))
        self.assertTrue(next(n for n in self.report.query({})["nodes"] if n["name"]=="main")["drain"])
        self.report.drain({"name": "main", "drain": False})
        self.assertFalse(hub.meter.heartbeat("main", a.snapshot()))

    def test_worker_auth_uses_hub_only_and_drain_changes_health(self):
        token = "a" * 32
        hub = self.start(HubServer(0, self.keys, token))
        worker_keys = ApiKeyStore(self.root / "worker.db", MemorySecretStore())
        _, local_secret = worker_keys.create("worker-only")
        meter = RemoteMeter(hub.server_port, "w1", token)
        worker = self.start(SubscriptionApiServer(
            ("127.0.0.1", 0), CodexSubscriptionClient(allow_login=False),
            api_keys=worker_keys, meter=meter,
        ))
        eventually(meter.healthy)
        self.assertEqual(self.post(worker, key=local_secret)[0], 401)
        self.assertEqual(self.post(worker)[0], 200)
        self.rows(2)
        self.assertEqual(self.keys.get(self.key.id).request_count, 1)
        self.report.drain({"name":"w1", "drain":True})
        meter.draining = meter._rpc("heartbeat", **worker.snapshot())["drain"]
        self.assertEqual(self.post(worker)[0], 503)
        conn = http.client.HTTPConnection("127.0.0.1", worker.server_port)
        try:
            conn.request("GET", "/health")
            self.assertEqual(conn.getresponse().status, 503)
        finally:
            conn.close()
