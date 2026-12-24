from __future__ import annotations

import json
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock, patch

from codex_subscription.api_keys import ApiKeyStore, MemorySecretStore
from codex_subscription.client import CodexSubscriptionClient
from codex_subscription.meter import Meter
from codex_subscription.metrics import Observation, ROUTES
from codex_subscription.subscription import MAX_AGE, SHORT, WEEK, Subscription, parse_usage


def sample(used, reset, short=None):
    windows = {"primary_window": dict(limit_window_seconds=WEEK, used_percent=used, reset_at=reset)}
    if short is not None:
        windows["secondary_window"] = dict(limit_window_seconds=SHORT, used_percent=short,
                                            reset_at=int(time.time()) + 500)
    return {"rate_limit": windows}


class SubscriptionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.keys = ApiKeyStore(Path(tmp.name) / "db", MemorySecretStore())
        self.key = self.keys.set_limits(self.keys.create("device")[0].id, {"weekly_points": 5000})
        self.meter = Meter(self.keys)
        self.addCleanup(self.meter.close)
        self.client = CodexSubscriptionClient(auth=Mock(), allow_login=False)
        self.client.auth.status.return_value.account_id = "private-account"
        self.sub = Subscription(self.keys, self.client)
        self.meter.subscription = self.sub
        self.now = int(time.time())
        self.reset = self.now + 86400
        self.owner = self.sub.owner()
        self.sub.record(self.owner, sample(30, self.reset), self.now - 20)

    def admit(self, model="gpt-6.3-astra", key=None, expected=""):
        key = key or self.key
        obs = Observation(key.id, ROUTES[0], model=model)
        self.assertEqual(self.meter.admit(key, obs), expected)
        return obs

    def settle(self, obs, tokens):
        obs.total = tokens
        obs.started = True
        obs.completed = True
        obs.outcome = "success"
        self.meter.finish(obs)

    def spent(self):
        return self.sub.view()["usage"].get(self.key.id, {}).get("spent", 0)

    def test_mixed_model_budget_and_independent_keys(self):
        self.settle(self.admit(), 25_000_000)
        self.settle(self.admit("gpt-6.2-sol"), 53_600_000)
        self.assertEqual(self.spent(), 4000)
        self.settle(self.admit(), 12_500_000)
        obs = self.admit(expected="weekly_points")
        self.assertEqual(obs.quota, {"remaining_points": 0, "resets_at": self.reset})
        other = self.keys.set_limits(self.keys.create("other")[0].id, {"weekly_points": 5000})
        self.settle(self.admit(key=other), 1)
        self.assertEqual(self.spent(), 5000)

    def test_terra_default_and_saved_policy(self):
        self.settle(self.admit("gpt-6.1-terra"), 47_500_000)
        self.assertEqual(self.spent(), 1000)
        self.sub.configure({"floor": 0, "rates": {"*": 125_000_000}})
        self.settle(self.admit("gpt-6.1-terra"), 12_500_000)
        self.assertEqual(self.spent(), 2000)

    def test_preserve_rate_per_request_and_idempotent_completion(self):
        first = self.admit()
        self.sub.configure({"floor": 0, "rates": {"*": 1000000}})
        self.settle(first, 12_500_000)
        self.settle(first, 12_500_000)
        self.assertEqual(self.spent(), 1000)
        self.settle(self.admit("custom-model"), 100000)
        self.assertEqual(self.spent(), 2000)

    def test_no_reset_on_five_hour_or_forecast_only(self):
        self.settle(self.admit(), 12_500_000)
        self.sub.record(self.owner, sample(30, self.reset, 100), self.now - 16)
        self.admit(expected="subscription_5h")
        self.sub.record(self.owner, sample(30, self.reset+4000, 0), self.now - 15)
        self.sub.record(self.owner, sample(0, self.reset+4000, 0), self.now - 14)
        self.assertEqual(self.spent(), 1000)
        self.assertEqual(self.sub.view()["resets"], self.reset+4000)

    def test_early_reset_races_and_inflight_requests(self):
        self.settle(self.admit(), 12_500_000)
        old = self.admit()
        self.sub.record(self.owner, sample(0, self.now+WEEK), self.now-1)
        self.assertEqual(self.spent(), 0)
        self.settle(self.admit(), 25_000_000)
        self.settle(old, 12_500_000)
        self.sub.record(self.owner, sample(75, self.reset), self.now-2)
        self.sub.record(self.owner, sample(0, self.now+WEEK), self.now)
        self.assertEqual(self.spent(), 2000)
        self.assertEqual(self.sub.view()["used"], 0)

    def test_scheduled_reset_requires_fresh_snapshot(self):
        self.settle(self.admit(), 12_500_000)
        with patch("time.time", return_value=self.reset+2):
            self.admit(expected="subscription_unavailable")
            self.sub.record(self.owner, sample(45, self.reset+WEEK), self.reset+1)
            self.assertEqual(self.spent(), 0)

    def test_owner_change_staleness_and_personal_floor(self):
        self.sub.configure({"floor": 70, "rates": {"*": 1000000}})
        self.admit(expected="subscription_reserve")
        self.client.auth.status.return_value.account_id = "other"
        self.assertTrue(self.sub.view()["stale"])
        self.admit(expected="subscription_unavailable")
        self.client.auth.status.return_value.account_id = "private-account"
        with patch("time.time", return_value=self.now+MAX_AGE):
            self.admit(expected="subscription_unavailable")
            self.admit(key=self.keys.set_limits(self.key.id, {}))

    def test_no_quota_refill_on_restart_and_limit_changes(self):
        self.settle(self.admit(), 25_000_000)
        self.keys.set_limits(self.key.id, {})
        key = self.keys.set_limits(self.key.id, {"weekly_points": 1000})
        other = Meter(self.keys)
        self.addCleanup(other.close)
        other.subscription = Subscription(self.keys, self.client)
        self.assertEqual(other.admit(key, Observation(key.id, ROUTES[0])), "weekly_points")

    def test_atomic_admission_estimate_and_refund(self):
        key = self.keys.set_limits(self.key.id, {"weekly_points": 2, "reserve": 12500})
        calls = [Observation(key.id, ROUTES[0]) for _ in range(8)]
        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(lambda obs: self.meter.admit(key, obs), calls))
        self.assertEqual(results.count(""), 2)
        a, b = [x for x in calls if x.admitted]
        a.outcome = "invalid"
        self.meter.finish(a)
        self.settle(b, None)
        self.assertEqual(self.sub.view()["usage"][key.id], {"spent": 1, "estimated": 1})
        self.admit(key=key)
        with self.keys._connection() as db:
            Meter._prune(db, self.now+1800)
        self.assertEqual(self.sub.view()["usage"][key.id]["estimated"], 2)

    def test_validation_and_non_week_windows(self):
        for amount in [0, -1, 1.5, True, 10**8+1]:
            with self.assertRaises(ValueError):
                self.keys.set_limits(self.key.id, {"weekly_points": amount})
        for policy in [{}, {"floor": 101, "rates": {"*": 1000000}},
                       {"floor": 0, "rates": {"*": 0}}, {"floor": 0, "rates": {"x": 1000000}}]:
            with self.assertRaises(ValueError):
                self.sub.configure(policy)
        for body in [None, {}, sample(-1, self.reset), sample(35, self.now),
                     sample(101, self.reset), sample(float("nan"), self.reset)]:
            with self.assertRaises(ValueError):
                parse_usage(body, self.now)
        windows = sample(55, self.reset, 10)["rate_limit"]
        swapped = {"primary_window": windows["secondary_window"],
                   "secondary_window": windows["primary_window"]}
        self.assertEqual(parse_usage({"rate_limit": swapped}, self.now)[:3], (55, self.reset, 10))
        del swapped["secondary_window"]
        with self.assertRaises(ValueError):
            parse_usage({"rate_limit": swapped}, self.now)

    def test_background_poll_only_when_needed_and_never_on_admit(self):
        with patch.object(self.sub, "sync") as sync:
            self.sub.poll_once()
            self.admit()
            sync.assert_not_called()
            with patch("time.time", return_value=self.now+65):
                self.sub.poll_once()
                sync.assert_called_once()
                sync.reset_mock()
                self.keys.set_enabled(self.key.id, False)
                self.sub.poll_once()
                self.keys.set_limits(self.key.id, {"daily": 20})
                self.keys.set_enabled(self.key.id, True)
                self.sub.poll_once()
                sync.assert_not_called()

    def test_explicitly_reject_unavailable_or_foreign_subscription(self):
        self.settle(self.admit(), 12_500_000)
        with patch("codex_subscription.subscription.extract_chatgpt_account_id", return_value="private-account"), \
             patch("codex_subscription.subscription.open_direct") as request:
            self.client.auth.get_access_token.return_value = "private-token"
            request.return_value.__enter__.return_value.read.return_value = json.dumps(
                {**sample(0, self.now+WEEK), "account_id": "wrong"}
            ).encode()
            with self.assertRaises(ValueError):
                self.sub.sync()
            self.assertEqual(self.spent(), 1000)

    @patch("codex_subscription.subscription.extract_chatgpt_account_id", return_value="private-account")
    @patch("codex_subscription.subscription.open_direct")
    def test_no_secrets_or_raw_response_in_cache_or_failure(self, request, account):
        body = {**sample(40, self.reset), "email": "private-email", "account_id": account.return_value}
        self.client.auth.get_access_token.return_value = "private-token"
        request.return_value.__enter__.return_value.read.return_value = json.dumps(body).encode()
        self.sub.sync()
        self.assertEqual(request.call_args.args[0].full_url, "https://chatgpt.com/backend-api/wham/usage")
        self.client.auth.get_access_token.assert_called_once_with(allow_login=False)
        self.assertEqual(self.sub.view()["used"], 40)
        with self.keys._connection() as db:
            self.assertNotIn("private-", str(tuple(db.execute("SELECT * FROM subscription_windows").fetchone())))
        self.assertNotIn("private-", json.dumps(self.sub.view()))
        request.side_effect = OSError("private-upstream-detail")
        with self.assertRaises(ValueError) as exc:
            self.sub.sync()
        self.assertNotIn("private-", str(exc.exception))
        self.assertEqual(self.sub.view()["used"], 40)
