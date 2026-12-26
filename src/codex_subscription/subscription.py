"""Subscription windows and per-application weekly budgets. No OAuth data in reports."""

from __future__ import annotations

import hashlib
import http.client
import json
import logging
import sqlite3
import threading
import time
import urllib.request
import uuid

from .auth import CodexOAuthError, extract_chatgpt_account_id
from .metrics import label
from .transport import open_direct

USAGE_URL = "https://chatgpt.com/backend-api/wham/usage"
WEEK = 7 * 86400
SHORT = 5 * 3600
MAX_AGE = 15 * 60
POINTS = 10_000
SCALE = 1_000_000  # integer micro-points
DEFAULT_RATES = {
    "gpt-6.3-astra": 125_000_000,
    "gpt-6.2-sol": 268_000_000,
    "gpt-6.1-terra": 475_000_000,
    "*": 125_000_000,
}

# Integer units per (uncached input, output); one cache read is the reference unit.
# Standard Codex ratios, not the USD estimates used by reports (OpenAI rate card 12642688).
WEIGHTS = {
    "gpt-6.3-astra": (20, 100),
    "gpt-6.2-astra": (20, 100),
    "gpt-6.2-sol": (20, 100),
    "gpt-6.1-sol": (20, 100),
    "gpt-6.1-terra": (20, 100),
    "gpt-6-astra": (10, 50),
    "gpt-6-sol": (10, 50),
    "gpt-6-luna": (10, 50),
    "gpt-5.6-sol": (10, 60),
    "gpt-5.6-terra": (10, 60),
    "gpt-5.6-luna": (10, 60),
    "gpt-5.3-codex": (10, 80),
    "gpt-5.2": (10, 80),
    "*": (20, 100),
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS subscription_windows (
    owner TEXT PRIMARY KEY, cycle TEXT NOT NULL, synced REAL NOT NULL,
    used REAL NOT NULL, resets INTEGER NOT NULL, short_used REAL, short_resets INTEGER
);
CREATE TABLE IF NOT EXISTS subscription_policy (
    id INTEGER PRIMARY KEY CHECK(id=1), floor INTEGER NOT NULL, rates TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS weekly_spend (
    cycle TEXT, key_id TEXT, spent INTEGER, estimated INTEGER,
    PRIMARY KEY(cycle, key_id)
);
CREATE TABLE IF NOT EXISTS weekly_holds (
    rid TEXT PRIMARY KEY, cycle TEXT, key_id TEXT, rate INTEGER, reserved INTEGER
);
"""


def _owner(account_id):
    return hashlib.sha256(account_id.encode()).hexdigest()


def parse_usage(body, now):
    """Only retain recognized windows; primary and secondary vary by plan."""
    limit = body.get("rate_limit") if isinstance(body, dict) else None
    windows = {}
    for name in ("primary_window", "secondary_window"):
        w = limit.get(name) if isinstance(limit, dict) else None
        if not isinstance(w, dict):
            continue
        duration, used, reset = (w.get(k) for k in ("limit_window_seconds", "used_percent", "reset_at"))
        if duration not in (WEEK, SHORT):
            continue
        if (type(used) not in (float, int) or not 0 <= used <= 100 or type(reset) is not int
                or not now < reset <= now + duration + 300 or duration in windows):
            raise ValueError("订阅窗口无效或已过期。")
        windows[duration] = (used, reset)
    if WEEK not in windows:
        raise ValueError("当前订阅没有可识别的周窗口。")
    return (*windows[WEEK], *windows.get(SHORT, (None, None)))


def _window(db, owner):
    return db.execute("SELECT * FROM subscription_windows WHERE owner=?", (owner,)).fetchone()


def _policy(db):
    row = db.execute("SELECT * FROM subscription_policy WHERE id=1").fetchone()
    if not row:
        return {"floor": 0, "rates": DEFAULT_RATES}
    return {"floor": row["floor"], "rates": json.loads(row["rates"])}


def _stale(row, now):
    return not row or not 0 <= now - row["synced"] < MAX_AGE or now >= row["resets"]


class Subscription:
    def __init__(self, store, client):
        self.store = store
        self.client = client
        self.stop = threading.Event()
        self.thread = None
        self.lock = threading.Lock()

    def owner(self):
        status = self.client.auth.status()
        return _owner(status.account_id) if status.logged_in and status.account_id else None

    def configure(self, policy):
        if not isinstance(policy, dict):
            raise ValueError("订阅策略无效。")
        floor, rates = policy.get("floor"), policy.get("rates")
        if type(floor) is not int or not 0 <= floor <= 100:
            raise ValueError("个人预留必须是 0 至 100 的整数百分比。")
        if not isinstance(rates, dict) or "*" not in rates or len(rates) > 256:
            raise ValueError("请设置其他模型的默认折算量。")
        for model, rate in rates.items():
            if model != "*" and not label(model):
                raise ValueError("模型标识无效。")
            if type(rate) is not int or not 100_000 <= rate <= 10**12:
                raise ValueError("每份预算的缓存读取 Token 数必须为 10 万至 1 万亿之间的整数。")
        with self.store._connection() as db:
            db.execute("INSERT OR REPLACE INTO subscription_policy VALUES(1,?,?)",
                       (floor, json.dumps(rates)))
        return {"ok": True}

    def sync(self):
        # Never hold a SQLite transaction while waiting for the network.
        with self.lock:
            try:
                token = self.client.auth.get_access_token(allow_login=False)
                account = extract_chatgpt_account_id(token)
                request = urllib.request.Request(
                    USAGE_URL, headers=self.client._headers(token, account, "application/json")
                )
                started = time.time()
                with open_direct(request, timeout=8) as response:
                    body = json.loads(response.read(1024 * 1024))
                if not isinstance(body, dict) or body.get("account_id", account) != account:
                    raise ValueError
            except (CodexOAuthError, OSError, ValueError, http.client.HTTPException, RecursionError):
                raise ValueError("订阅同步失败，请检查登录和网络；已保留上次记录。") from None
            self.record(_owner(account), body, started)
        return {"ok": True}

    def record(self, owner, body, started):
        used, resets, short, short_reset = parse_usage(body, time.time())
        with self.store._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            prev = _window(db, owner)
            if prev and prev["synced"] >= started:
                return
            # A forecast change alone (or a 5h reset) cannot mint another budget.
            new_cycle = (not prev or started >= prev["resets"] or
                         (resets > prev["resets"] + 60 and used < prev["used"]
                          and (used == 0 or prev["used"] - used >= 5)))
            cycle = uuid.uuid4().hex if new_cycle else prev["cycle"]
            db.execute("INSERT OR REPLACE INTO subscription_windows VALUES(?,?,?,?,?,?,?)",
                       (owner, cycle, started, used, resets, short, short_reset))
            if new_cycle:
                db.execute("""DELETE FROM weekly_spend
                    WHERE cycle NOT IN (SELECT cycle FROM subscription_windows)
                    AND cycle NOT IN (SELECT cycle FROM weekly_holds)""")

    def view(self):
        owner = self.owner()
        with self.store._connection() as db:
            db.execute("BEGIN")
            row = _window(db, owner)
            info = dict(**_policy(db), stale=_stale(row, time.time()), usage={},
                        weights={m: {"input": i, "cached": 1, "output": o}
                                 for m, (i, o) in WEIGHTS.items()})
            if row:
                info.update({k: row[k] for k in ("synced", "used", "resets", "short_used", "short_resets")})
                info["usage"] = {
                    r["key_id"]: {"spent": r["spent"] / SCALE, "estimated": r["estimated"] / SCALE}
                    for r in db.execute("SELECT * FROM weekly_spend WHERE cycle=?", (row["cycle"],))
                }
            return info

    def poll_once(self):
        with self.store._connection() as db:
            active = db.execute("""SELECT 1 FROM api_keys WHERE enabled=1
                AND limits_json LIKE '%"weekly_points"%' LIMIT 1""").fetchone()
            if not active:
                return
            row = _window(db, self.owner())
        now = time.time()
        if _stale(row, now) or now - row["synced"] >= 60:
            self.sync()

    def start(self):
        def poll():
            while not self.stop.is_set():
                try:
                    self.poll_once()
                except (ValueError, OSError, CodexOAuthError, sqlite3.Error):
                    logging.warning("Subscription sync unavailable; retaining previous snapshot.")
                    self.stop.wait(45)
                self.stop.wait(5)
        self.thread = threading.Thread(target=poll, daemon=True, name="csub-subscription")
        self.thread.start()

    def close(self):
        self.stop.set()
        if self.thread:
            self.thread.join(2)


def _units(tokens, rate):
    # Integer round-to-nearest, without a floating-point balance.
    return max(int(tokens > 0), (tokens * POINTS * SCALE + rate // 2) // rate)


def _weighted_tokens(event):
    """Return cache-read equivalents and whether the usage split had to be estimated."""
    inp, out, cached = event["input_tokens"], event["output_tokens"], event["cached"]
    total = event["total"]
    input_weight, output_weight = WEIGHTS.get(event["model"], WEIGHTS["*"])
    if inp is None or out is None or inp + out != total:
        return total * input_weight, True
    estimated = cached is None or not 0 <= cached <= inp
    reads = 0 if estimated else cached
    # Writes are part of input and reasoning is part of output. Neither is additive.
    return (inp - reads) * input_weight + reads + out * output_weight, estimated and inp > 0


def _weekly_block(window, left, floor, now):
    if not left:
        return "weekly_points"
    if 100 - window["used"] <= floor:
        return "subscription_reserve"
    if window["short_used"] == 100 and window["short_resets"] > now:
        return "subscription_5h"
    return ""


def _weekly_balance(db, cycle, key_id, points):
    row = db.execute("SELECT spent,estimated FROM weekly_spend WHERE cycle=? AND key_id=?",
                     (cycle, key_id)).fetchone()
    spent, estimated = row or (0, 0)
    return spent, estimated, max(0, points * SCALE - spent)


def key_budget(db, owner, key_id, points, now):
    """Return only this application's budget, never the underlying account snapshot."""
    window = _window(db, owner)
    if _stale(window, now):
        return dict(limit_points=points, used_points=None, estimated_points=None,
                    reserved_points=None, remaining_points=None, resets_at=None), "subscription_unavailable"
    cycle = window["cycle"]
    spent, estimated, left = _weekly_balance(db, cycle, key_id, points)
    held = db.execute("SELECT COALESCE(SUM(reserved),0) FROM weekly_holds WHERE cycle=? AND key_id=?",
                      (cycle, key_id)).fetchone()[0]
    reason = _weekly_block(window, left, _policy(db)["floor"], now)
    if reason in ("subscription_reserve", "subscription_5h"):
        reason = "temporarily_unavailable"
    return dict(limit_points=points, used_points=(spent - held) / SCALE,
                estimated_points=estimated / SCALE, reserved_points=held / SCALE,
                remaining_points=left / SCALE, resets_at=window["resets"]), reason


def reserve(db, owner, obs, limits, tokens, now):
    window = _window(db, owner)
    if _stale(window, now):
        return "subscription_unavailable"
    policy = _policy(db)
    cycle = window["cycle"]
    _, _, left = _weekly_balance(db, cycle, obs.key_id, limits["weekly_points"])
    reason = _weekly_block(window, left, policy["floor"], now)
    reset = window["short_resets"] if reason == "subscription_5h" else window["resets"]
    obs.quota = {"resets_at": reset, "remaining_points": left / SCALE}
    if reason:
        return reason
    rate = policy["rates"].get(obs.model, policy["rates"]["*"])
    input_weight, _ = WEIGHTS.get(obs.model, WEIGHTS["*"])
    hold = min(left, max(1, _units(tokens * input_weight, rate)))
    db.execute("INSERT INTO weekly_holds VALUES(?,?,?,?,?)",
               (obs.rid, cycle, obs.key_id, rate, hold))
    db.execute("""INSERT INTO weekly_spend VALUES (?,?,?,0)
        ON CONFLICT(cycle,key_id) DO UPDATE SET spent=spent+excluded.spent""",
               (cycle, obs.key_id, hold))
    return ""


def settle(db, rid, event=None):
    hold = db.execute("SELECT * FROM weekly_holds WHERE rid=?", (rid,)).fetchone()
    if not hold:
        return
    if event is None:  # Started without usage, or a lease expired.
        spent = estimate = hold["reserved"]
    elif event["total"] is None:  # Rejected before inference.
        spent = estimate = 0
    else:
        weighted, estimated = _weighted_tokens(event)
        spent = _units(weighted, hold["rate"])
        estimate = spent if estimated else 0
    db.execute("""UPDATE weekly_spend SET spent=spent+?, estimated=estimated+?
        WHERE cycle=? AND key_id=?""",
               (spent - hold["reserved"], estimate, hold["cycle"], hold["key_id"]))
    db.execute("DELETE FROM weekly_holds WHERE rid=?", (rid,))
