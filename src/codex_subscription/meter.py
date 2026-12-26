"""Local and coordinator accounting. No request bodies or secrets in the event queue."""

from __future__ import annotations

import json
import queue
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator

from .api_keys import ApiKeyRecord, ApiKeyStore, _now, _record
from .auth import CodexOAuthError
from .metrics import Observation, WRITE_FIELDS
from .reports import UsageStats
from . import subscription

SCHEMA = """
CREATE TABLE IF NOT EXISTS requests (
    rid TEXT PRIMARY KEY, at REAL NOT NULL, node TEXT, key_id TEXT, route TEXT,
    model TEXT, actual TEXT, effort TEXT, stream INTEGER, status INTEGER,
    outcome TEXT, reason TEXT, queue_ms INTEGER, first_ms INTEGER, duration_ms INTEGER,
    input_tokens INTEGER, output_tokens INTEGER, cached INTEGER, reasoning INTEGER,
    total INTEGER, images_in INTEGER, images_out INTEGER, rate REAL
);
CREATE INDEX IF NOT EXISTS requests_time ON requests(at);
CREATE INDEX IF NOT EXISTS requests_key ON requests(key_id, at);
CREATE INDEX IF NOT EXISTS requests_model ON requests(model, at);
CREATE TABLE IF NOT EXISTS report_versions (day INTEGER PRIMARY KEY, version INTEGER);
CREATE TRIGGER IF NOT EXISTS report_added AFTER INSERT ON requests BEGIN
    INSERT INTO report_versions VALUES (CAST(new.at/86400 AS INTEGER),1)
    ON CONFLICT(day) DO UPDATE SET version=version+1;
END;
CREATE TRIGGER IF NOT EXISTS report_removed AFTER DELETE ON requests BEGIN
    UPDATE report_versions SET version=version+1 WHERE day=CAST(old.at/86400 AS INTEGER);
END;
CREATE TABLE IF NOT EXISTS spend (
    key_id TEXT, period TEXT, tokens INTEGER, calls INTEGER, estimated INTEGER,
    PRIMARY KEY(key_id, period)
);
CREATE TABLE IF NOT EXISTS leases (
    rid TEXT PRIMARY KEY, key_id TEXT, at REAL, reserved INTEGER, node TEXT, renewed REAL
);
CREATE INDEX IF NOT EXISTS leases_key ON leases(key_id);
CREATE TABLE IF NOT EXISTS nodes (
    name TEXT PRIMARY KEY, seen REAL, data TEXT
);
CREATE TABLE IF NOT EXISTS drained (name TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS prices (
    model TEXT PRIMARY KEY, input REAL, output REAL, cached REAL
);
"""
_COLUMNS = tuple(Observation.__dataclass_fields__)
_INSERT = ("INSERT OR IGNORE INTO requests (" + ",".join(_COLUMNS) + ") VALUES ("
           + ",".join(":" + k for k in _COLUMNS) + ")")
LEASE_SECONDS = 900
LIMIT_ORDER = ("concurrency", "rpm", "tpm", "daily", "monthly", "total")


def periods(at: float) -> dict[str, str]:
    day = datetime.fromtimestamp(at, timezone.utc).date().isoformat()
    return {"rpm": "m" + str(int(at // 60)), "daily": day, "monthly": day[:7], "total": "*"}


def balances(db: sqlite3.Connection, key_id: str, now: float) -> dict:
    buckets = periods(now)
    rows = db.execute(
        "SELECT * FROM spend WHERE key_id=? AND period IN (?,?,?,?)",
        (key_id, *buckets.values()),
    )
    values = {r["period"]: r for r in rows}
    usage = {k: values[v]["tokens"] if v in values else 0 for k, v in buckets.items()}
    usage["estimated"] = values["*"]["estimated"] if "*" in values else 0
    usage["tpm"] = usage["rpm"]
    usage["rpm"] = values[buckets["rpm"]]["calls"] if buckets["rpm"] in values else 0
    usage["concurrency"] = db.execute(
        "SELECT COUNT(*) FROM leases WHERE key_id=? AND renewed>?", (key_id, now - LEASE_SECONDS)
    ).fetchone()[0]
    return usage


def _blocked(limits, used):
    return next((k for k in LIMIT_ORDER if k in limits and used[k] >= limits[k]), "")


def _quota(db, key, owner, now):
    limits = key.limits
    used = balances(db, key.id, now)
    current = datetime.fromtimestamp(now, timezone.utc)
    next_month = datetime(current.year + (current.month == 12), current.month % 12 + 1, 1,
                          tzinfo=timezone.utc)
    minute = (int(now) // 60 + 1) * 60
    resets = dict(rpm=minute, tpm=minute, daily=(int(now) // 86400 + 1) * 86400,
                  monthly=int(next_month.timestamp()))
    counters = {}
    for name in LIMIT_ORDER:
        limit = limits.get(name)
        counters[name] = dict(limit=limit, used=used[name], resets_at=resets.get(name),
                              remaining=max(0, limit - used[name]) if limit is not None else None)
    weekly, reason = None, ""
    if "weekly_points" in limits:
        weekly, reason = subscription.key_budget(db, owner, key.id, limits["weekly_points"], now)
    reason = _blocked(limits, used) or reason
    status = "limited" if reason else "available"
    if reason in ("subscription_unavailable", "temporarily_unavailable"):
        status = "unavailable"
    return dict(as_of=int(now), status=status, reason=reason or None,
                expires_at=limits.get("expires_at"), weekly=weekly, limits=counters,
                estimated_tokens=used["estimated"])


def _charge(db, key_id, at, tokens, calls, estimated=0):
    db.executemany(
        """INSERT INTO spend VALUES (?,?,?,?,?) ON CONFLICT(key_id,period)
           DO UPDATE SET tokens=tokens+excluded.tokens, calls=calls+excluded.calls,
                         estimated=estimated+excluded.estimated""",
        [(key_id, period, tokens, calls, estimated) for period in periods(at).values()],
    )


def initialize(store: ApiKeyStore) -> None:
    with store._connection() as db:
        db.executescript(SCHEMA + subscription.SCHEMA)
        # The dashboard and API can start concurrently on an existing database.
        db.execute("BEGIN IMMEDIATE")
        for table, names, kind in (("requests", WRITE_FIELDS, "INTEGER"),
                                   ("prices", ("write_30m", "write_12h"), "REAL")):
            columns = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
            for name in names:
                if name not in columns:
                    db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")


class Meter:
    def __init__(self, store: ApiKeyStore, client=None) -> None:
        initialize(store)
        self.store = store
        self._reader = sqlite3.connect(store.path, check_same_thread=False, isolation_level=None)
        self._reader.row_factory = sqlite3.Row
        self._reader.execute("PRAGMA query_only=ON")
        self._lock = threading.Lock()
        self._stats = UsageStats()
        self._stats_slots = threading.BoundedSemaphore(2)
        self._live = set()
        self.events: queue.Queue = queue.Queue(maxsize=4096)
        self.dropped = 0
        self._closing = threading.Event()
        self._writer = threading.Thread(target=self._run, name="csub-meter", daemon=True)
        self._writer.start()
        self.subscription = subscription.Subscription(store, client) if client else None
        if self.subscription:
            self.subscription.start()

    def lookup(self, fingerprint: str) -> ApiKeyRecord | None:
        with self._lock:
            row = self._reader.execute(
                "SELECT * FROM api_keys WHERE secret_hash=? AND enabled=1", (fingerprint,)
            ).fetchone()
        return _record(row) if row else None

    def usage(self, key: ApiKeyRecord, days: int | None = None) -> dict:
        owner = None
        if days is None and "weekly_points" in key.limits and self.subscription:
            try:
                owner = self.subscription.owner()
            except (OSError, ValueError, CodexOAuthError):
                pass  # No verified account: report an unavailable budget instead of a fresh one.
        if days is not None and not self._stats_slots.acquire(blocking=False):
            raise OSError("Usage queries busy")
        try:
            with self.store._connection() as db:
                db.execute("PRAGMA query_only=ON")
                db.execute("BEGIN")
                if days is not None:
                    return self._stats.for_key(db, key.id, days, time.time())
                return _quota(db, key, owner, time.time())
        finally:
            if days is not None:
                self._stats_slots.release()

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        with self.store._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def admit(self, key: ApiKeyRecord, obs: Observation) -> str:
        limits = key.limits
        if limits.get("expires_at", float("inf")) <= time.time():
            return "expired"
        if not limits or set(limits) <= {"expires_at", "reserve"}:
            obs.admitted = True
            return ""
        owner = None
        if "weekly_points" in limits:
            if not self.subscription:
                return "subscription_unavailable"
            try:
                owner = self.subscription.owner()
            except (OSError, ValueError, CodexOAuthError):
                return "subscription_unavailable"
        with self._transaction() as db:
            now = time.time()
            used = balances(db, key.id, now)
            reason = _blocked(limits, used)
            if reason:
                return reason
            # The backend can exceed a requested output budget. Reserve at most the
            # remaining balance, then account actual usage even when it overruns.
            remaining = [limits[k] - used[k] for k in ("tpm", "daily", "monthly", "total")
                         if k in limits]
            reserved = 0
            if remaining or "weekly_points" in limits:
                reserved = min([limits.get("reserve", 1024), *remaining])
            if "weekly_points" in limits:
                reason = subscription.reserve(db, owner, obs, limits, reserved, now)
                if reason:
                    return reason
            db.execute("INSERT INTO leases VALUES (?,?,?,?,?,?)",
                       (obs.rid, key.id, now, reserved, obs.node, now))
            _charge(db, key.id, now, reserved, 1)
        if obs.node == "local":
            with self._lock:
                self._live.add(obs.rid)
        obs.admitted = obs.limited = True
        return ""

    def finish(self, obs: Observation) -> None:
        with self._lock:
            self._live.discard(obs.rid)
        self.submit(obs.finish(), obs.admitted, obs.limited, obs.started)

    def submit(self, event: dict, admitted: bool, limited: bool, started: bool) -> None:
        item = (event, admitted, limited, started)
        if limited:
            try:
                with self._transaction() as db:
                    self._save(db, *item)
                return
            except sqlite3.Error:
                # During transient contention keep the reservation, retry in the writer.
                pass
        try:
            self.events.put_nowait(item)
        except queue.Full:
            self.dropped += 1

    @staticmethod
    def _save(db, event, admitted, limited, started) -> None:
        if not db.execute(_INSERT, event).rowcount:
            return
        key_id = event["key_id"]
        if key_id:
            db.execute(
                """UPDATE api_keys SET last_used_at=?,request_count=request_count+1
                   WHERE id=?""", (_now(), key_id),
            )
        if not admitted:
            return
        if limited:
            lease = db.execute(
                "SELECT * FROM leases WHERE key_id=? AND rid=? AND node=?",
                (key_id, event["rid"], event["node"]),
            ).fetchone()
            if not lease:
                return
            db.execute("DELETE FROM leases WHERE rid=?", (event["rid"],))
            reserved = lease["reserved"]
            estimate = reserved if (started and event["total"] is None
                                      and event["outcome"] not in ("invalid", "denied")
                                      and not event["reason"].startswith(("oauth", "backend_"))) else 0
            _charge(db, key_id, lease["at"], (event["total"] or estimate) - reserved,
                    0, estimate)
            subscription.settle(db, event["rid"], None if estimate else event)
        else:
            _charge(db, key_id, event["at"], event["total"] or 0, 1)

    def _run(self) -> None:
        # One persistent WAL writer; bound both batch size and publication delay.
        with self.store._connection() as db:
            cleanup_at = 0.0
            while not self._closing.is_set() or not self.events.empty():
                batch = []
                try:
                    batch.append(self.events.get(timeout=0.1))
                    if self.events.qsize() < 32:
                        self._closing.wait(0.025)
                    while len(batch) < 128:
                        batch.append(self.events.get_nowait())
                except queue.Empty:
                    pass
                try:
                    with db:
                        for item in batch:
                            self._save(db, *item)
                        now = time.time()
                        if cleanup_at <= now:
                            with self._lock:
                                live = list(self._live)
                            self._renew(db, "local", live)
                            self._prune(db, now)
                            cleanup_at = now + 300
                except (sqlite3.Error, OverflowError):
                    self.dropped += len(batch)
                finally:
                    for _ in batch:
                        self.events.task_done()

    @staticmethod
    def _prune(db, now):
        db.execute("DELETE FROM requests WHERE rowid IN "
                   "(SELECT rowid FROM requests WHERE at < ? LIMIT 5000)", (now - 90 * 86400,))
        db.execute("DELETE FROM report_versions WHERE day<?", (int(now//86400)-95,))
        for row in db.execute("SELECT * FROM leases WHERE renewed<=?", (now - LEASE_SECONDS,)):
            _charge(db, row["key_id"], row["at"], 0, 0, row["reserved"])
            subscription.settle(db, row["rid"])
        db.execute("DELETE FROM leases WHERE renewed<=?", (now - LEASE_SECONDS,))
        db.execute("DELETE FROM spend WHERE period LIKE 'm%' AND period < ?",
                   (periods(now - 3600)["rpm"],))
        db.execute("DELETE FROM spend WHERE length(period)=10 AND period<?",
                   (periods(now - 2 * 86400)["daily"],))
        db.execute("DELETE FROM spend WHERE length(period)=7 AND period<?",
                   (periods(now - 62 * 86400)["monthly"],))

    @staticmethod
    def _renew(db, node, live):
        now = time.time()
        db.executemany("UPDATE leases SET renewed=? WHERE node=? AND rid=?",
                       [(now, node, rid) for rid in live])

    def heartbeat(self, node: str, data: dict, live=()) -> bool:
        with self.store._connection() as db:
            self._renew(db, node, live)
            db.execute("INSERT OR REPLACE INTO nodes VALUES (?,?,?)",
                       (node, time.time(), json.dumps(data)))
            return bool(db.execute("SELECT 1 FROM drained WHERE name=?", (node,)).fetchone())

    def close(self) -> None:
        self._closing.set()
        if self.subscription:
            self.subscription.close()
        self._writer.join(6)
        with self._lock:
            self._reader.close()
