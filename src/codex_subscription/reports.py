"""Indexed projections for key holders and the local management UI."""

from __future__ import annotations

import json
import math
import threading
import time
from collections import Counter, OrderedDict
from datetime import datetime, timezone

from . import pricing
from .api_keys import ApiKeyStore
from .metrics import OUTCOMES, ROUTES, label

USAGE_DAYS = (1, 7, 30)


class Histogram:
    def __init__(self):
        self.hist = Counter()

    def step(self, value):
        if value is not None:
            self.hist[value] += 1

    def finalize(self):
        return json.dumps(self.hist)


# Rejections are tracked separately from attempted backend operations.
_STATS = """
COUNT(*) AS requests,
COUNT(*) FILTER (WHERE outcome='success') AS success,
COUNT(*) FILTER (WHERE outcome IN ('success','upstream','incomplete','timeout','internal')) AS attempts,
COUNT(*) FILTER (WHERE outcome='limited') AS limited,
COUNT(*) FILTER (WHERE outcome='cancelled') AS cancelled,
COUNT(*) FILTER (WHERE outcome IN ('denied','invalid','unavailable')) AS rejected,
COUNT(*) FILTER (WHERE outcome='success' AND total IS NULL) AS missing,
COALESCE(SUM(total),0) AS tokens,
COALESCE(SUM(input_tokens),0) AS input_tokens, COALESCE(SUM(output_tokens),0) AS output_tokens,
COALESCE(SUM(cached) FILTER (WHERE cached BETWEEN 0 AND input_tokens),0) AS cached,
COALESCE(SUM(reasoning),0) AS reasoning,
COUNT(*) FILTER (WHERE cached BETWEEN 0 AND input_tokens) AS read_samples,
COUNT(cache_write) AS write_samples,
COUNT(input_tokens) AS input_samples, COUNT(reasoning) AS reasoning_samples,
COALESCE(SUM(input_tokens) FILTER (WHERE cached BETWEEN 0 AND input_tokens),0) AS measured_input,
COALESCE(SUM(cache_write),0) AS cache_write,
COALESCE(SUM(write_30m),0) AS write_30m, COALESCE(SUM(write_12h),0) AS write_12h,
COALESCE(SUM(images_in),0) AS images_in, COALESCE(SUM(images_out),0) AS images_out,
SUM(first_ms) AS first_ms, COUNT(first_ms) AS samples, histogram(first_ms) AS hist,
SUM(rate) AS rate, COUNT(rate) AS rates,
SUM(duration_ms) FILTER (WHERE outcome='success') AS duration_ms,
MAX(at) FILTER (WHERE outcome='success') AS last_success,
MAX(at) FILTER (WHERE outcome IN ('upstream','timeout','incomplete')) AS last_error
"""


def _hit_rate(counts):
    return 100 * counts["cached"] / counts["measured_input"] if counts["measured_input"] else None


def _combine(parts):
    counts = Counter()
    hist = Counter()
    last = {"last_success": None, "last_error": None}
    for part in parts:
        for name, value in part.items():
            if name in last:
                last[name] = max(last[name] or 0, value or 0) or None
            elif name == "hist":
                hist.update(value)
            else:
                counts[name] += value or 0
    p95 = None
    remain = math.ceil(counts["samples"] * .95)
    for value in sorted(hist):
        remain -= hist[value]
        if remain <= 0:
            p95 = value
            break
    for name, n in (("first_ms", "samples"), ("rate", "rates"), ("duration_ms", "success")):
        counts[name] = round(counts[name] / counts[n], 1 if name == "rate" else 0) if counts[n] else None
    return {**counts, **last, "p95": p95, "hit_rate": _hit_rate(counts),
            "non_cached": counts["measured_input"] - counts["cached"],
            "cost_usd": counts["cost_usd"] if counts["priced_tokens"] else None,
            "savings_usd": counts["savings_usd"] if counts["priced_tokens"] else None,
            "priced_tokens": counts["priced_tokens"]}


def _public_totals(parts):
    counts = _combine(parts)
    attempts = counts.get("attempts", 0)
    result = {name: counts.get(name, 0) for name in (
        "requests", "attempts", "success", "limited", "rejected", "cancelled", "missing",
        "tokens", "input_tokens", "output_tokens", "input_samples", "read_samples",
        "write_samples", "reasoning_samples", "measured_input", "images_in", "images_out",
    )}
    for name, samples in (("cached", "read_samples"), ("non_cached", "read_samples"),
                          ("cache_write", "write_samples"), ("reasoning", "reasoning_samples")):
        result[name] = counts[name] if result[samples] else None
    return dict(result, success_rate=100 * counts["success"] / attempts if attempts else None,
                hit_rate=counts["hit_rate"], first_ms=counts["first_ms"],
                p95_first_ms=counts["p95"], duration_ms=counts["duration_ms"])


class UsageStats:
    def __init__(self):
        self._cache = OrderedDict()
        self._lock = threading.Lock()
        self._size = 0

    def _slice(self, db, sql, params, step, offset, version):
        key = (sql, *params, step, offset, version)
        if version is not None:
            with self._lock:
                if key in self._cache:
                    self._cache.move_to_end(key)
                    return self._cache[key][0]
        rows = []
        size = 0
        for row in db.execute(
            "SELECT model,key_id,node,cast((at+?)/? AS INTEGER)*?-? AS bucket,"
            + pricing.PRICE_CLASS + " AS price_class," + _STATS + sql
            + " GROUP BY bucket,model,key_id,node,price_class",
            [offset, step, step, offset, *params],
        ):
            part = dict(row)
            group = tuple(part.pop(name) for name in ("model", "key_id", "node", "bucket", "price_class"))
            part["hist"] = {int(k): v for k, v in json.loads(part["hist"] or "{}").items()}
            size += len(part) + len(part["hist"])
            rows.append((group, part))
        if version is not None and size <= 200000:
            with self._lock:
                if key not in self._cache:
                    self._cache[key] = rows, size
                    self._size += size
                while self._size > 200000 or len(self._cache) > 192:
                    _, (_, removed) = self._cache.popitem(last=False)
                    self._size -= removed
        return rows

    def for_key(self, db, key_id, days, now):
        # Scope the SQL itself. Never construct the admin report (logs, names, nodes, prices).
        if type(days) is not int or days not in USAGE_DAYS or not key_id:
            raise ValueError("Invalid usage range or key")
        db.create_aggregate("histogram", 1, Histogram)
        versions = dict(db.execute("SELECT day,version FROM report_versions"))
        start = (int(now // 86400) + 1 - days) * 86400
        sql = " FROM requests WHERE key_id=? AND at>=? AND at<?"
        parts, daily, models = [], [], {}
        for lo in range(start, start + days * 86400, 86400):
            hi = min(lo + 86400, now)
            version = versions.get(lo // 86400, 0) if hi - lo == 86400 else None
            day = []
            for dims, part in self._slice(db, sql, [key_id, lo, hi], 86400, 0, version):
                day.append(part)
                models.setdefault(dims[0], []).append(part)
            parts.extend(day)
            date = datetime.fromtimestamp(lo, timezone.utc).date().isoformat()
            daily.append(dict(date=date, **_public_totals(day)))
        ranked = [dict(model=model, **_public_totals(values)) for model, values in models.items()]
        ranked.sort(key=lambda r: (-r["tokens"], -r["requests"], r["model"] or ""))
        return dict(as_of=int(now), start_at=start, days=days, timezone="UTC",
                    summary=_public_totals(parts), daily=daily, by_model=ranked[:50],
                    models_truncated=len(ranked) > 50)


class Reports(UsageStats):
    def __init__(self, keys: ApiKeyStore):
        from .meter import initialize
        super().__init__()
        self.keys = keys
        initialize(keys)

    def limits(self):
        from .meter import balances
        now = time.time()
        with self.keys._connection() as db:
            return {row["id"]: balances(db, row["id"], now)
                    for row in db.execute("SELECT id FROM api_keys WHERE limits_json IS NOT NULL")}

    def drain(self, body):
        name, drain = body.get("name"), body.get("drain")
        if not label(name) or type(drain) is not bool:
            raise ValueError("无效的节点操作。")
        with self.keys._connection() as db:
            if not db.execute("SELECT 1 FROM nodes WHERE name=?", (name,)).fetchone():
                raise ValueError("未找到节点。")
            if drain:
                db.execute("INSERT OR IGNORE INTO drained VALUES (?)", (name,))
            else:
                db.execute("DELETE FROM drained WHERE name=?", (name,))
        return {"ok": True}

    def price(self, body):
        model = label(body.get("model"))
        if not model:
            raise ValueError("模型名无效。")
        with self.keys._connection() as db:
            if body.get("remove") is True:
                db.execute("DELETE FROM prices WHERE model=?", (model,))
            else:
                prices = [body.get(k) for k in pricing.FIELDS]
                if any(not (type(p) in (int, float) and 0 <= p <= 10**6)
                       for i, p in enumerate(prices) if i < 3 or p is not None):
                    raise ValueError("价格必须是非负数字。")
                db.execute("INSERT OR REPLACE INTO prices "
                           "(model,input,output,cached,write_30m,write_12h) VALUES(?,?,?,?,?,?)",
                           (model, *prices))
        return {"ok": True}

    def query(self, body):
        now = time.time()
        start, end = body.get("start", now - 86400), body.get("end", now + 1)
        page = body.get("page", 0)
        if (not all(type(t) in (int, float) and 0 <= t <= now + 86401 for t in (start, end))
                or not 0 < end - start <= 91 * 86400 or type(page) is not int
                or not 0 <= page <= 10**7):
            raise ValueError("请选择有效的时间范围和页码。")
        where = ["at>=?", "at<?"]
        params = [start, end]
        for field in ("key_id", "model", "node", "outcome", "route"):
            value = body.get(field)
            if value:
                if not label(value):
                    raise ValueError("筛选条件无效。")
                where.append(field + "=?")
                params.append(value)
        sql = " FROM requests WHERE " + " AND ".join(where)
        with self.keys._connection() as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            db.create_aggregate("histogram", 1, Histogram)
            drained = {row[0] for row in db.execute("SELECT name FROM drained")}
            nodes = [dict(name=r["name"], seen=r["seen"], online=now-r["seen"] < 16,
                          drain=r["name"] in drained,
                          **json.loads(r["data"])) for r in db.execute("SELECT * FROM nodes ORDER BY name")]
            result = dict(
                nodes=nodes, outcomes=OUTCOMES, routes=ROUTES,
                models=[r[0] for r in db.execute(
                    "SELECT DISTINCT model FROM requests WHERE model!='' ORDER BY model LIMIT 500")],
                keys={r["id"]: r["name"] for r in db.execute("SELECT id,name FROM api_keys")},
                prices={r["model"]: dict(r) for r in db.execute("SELECT * FROM prices")},
                standard_prices=pricing.STANDARD, price_date=pricing.AS_OF,
                short_limit=pricing.SHORT_LIMIT,
            )
            if body.get("logs"):
                rows = [dict(r) for r in db.execute(
                    "SELECT *" + sql + " ORDER BY at DESC,rowid DESC LIMIT 26 OFFSET ?",
                    [*params, page * 25])]
                return {**result, "logs": rows[:25], "more": len(rows) > 25}
            step = 3600 if end - start <= 26 * 3600 else 86400
            offset = body.get("offset", 0)
            if type(offset) is not int or abs(offset) > 86400:
                raise ValueError("时区无效。")
            versions = dict(db.execute("SELECT day,version FROM report_versions"))
            groups = [{}, {}, {}]
            series = {}
            days = {}
            parts = []
            for day in range(int(start // 86400), math.ceil(end / 86400)):
                lo, hi = max(start, day * 86400), min(end, (day+1) * 86400)
                version = versions.get(day, 0) if hi-lo == 86400 else None
                for dims, part in self._slice(db, sql, [lo, hi, *params[2:]], step, offset, version):
                    # Keep cached slices independent of user-editable prices.
                    part = {**part, **pricing.estimate(dims[0], dims[4], part, result["prices"])}
                    parts.append(part)
                    for idx, name in enumerate(dims[:3]):
                        groups[idx].setdefault(name, []).append(part)
                    bucket = dims[3]
                    local_day = (bucket + offset) // 86400 * 86400 - offset
                    days.setdefault(local_day, []).append(part)
                    totals = series.setdefault(bucket, Counter())
                    for name in ("requests", "tokens", "success", "cached", "measured_input"):
                        totals[name] += part[name]
            if not parts:
                empty = dict(db.execute("SELECT " + _STATS + " FROM requests WHERE 0").fetchone())
                empty["hist"] = {}
                parts.append(empty)
            def ranked(mapping):
                rows = [dict(name=k, **_combine(v)) for k, v in mapping.items()]
                return sorted(rows, key=lambda r: (-r["tokens"], -r["requests"]))[:500]
            return {**result, "summary": _combine(parts), "by_model": ranked(groups[0]),
                    "by_key": ranked(groups[1]), "by_node": ranked(groups[2]),
                    "daily": [dict(bucket=t, **_combine(days[t])) for t in sorted(days, reverse=True)],
                    "series": [dict(bucket=t, hit_rate=_hit_rate(series[t]), **series[t])
                               for t in sorted(series)], "step": step}
