"""Indexed, read-only projections for the local management UI."""

from __future__ import annotations

import json
import math
import threading
import time
from collections import Counter, OrderedDict

from .api_keys import ApiKeyStore
from .meter import balances, initialize
from .metrics import OUTCOMES, ROUTES, label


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
COALESCE(SUM(cached),0) AS cached, COALESCE(SUM(reasoning),0) AS reasoning,
COALESCE(SUM(images_in),0) AS images_in, COALESCE(SUM(images_out),0) AS images_out,
SUM(first_ms) AS first_ms, COUNT(first_ms) AS samples, histogram(first_ms) AS hist,
SUM(rate) AS rate, COUNT(rate) AS rates,
SUM(duration_ms) FILTER (WHERE outcome='success') AS duration_ms,
MAX(at) FILTER (WHERE outcome='success') AS last_success,
MAX(at) FILTER (WHERE outcome IN ('upstream','timeout','incomplete')) AS last_error
"""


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
    return {**counts, **last, "p95": p95}


class Reports:
    def __init__(self, keys: ApiKeyStore):
        self.keys = keys
        self._cache = OrderedDict()
        self._lock = threading.Lock()
        self._size = 0
        initialize(keys)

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
            + _STATS + sql + " GROUP BY bucket,model,key_id,node",
            [offset, step, step, offset, *params],
        ):
            part = dict(row)
            group = tuple(part.pop(name) for name in ("model", "key_id", "node", "bucket"))
            part["hist"] = {int(k): v for k, v in json.loads(part["hist"] or "{}").items()}
            size += 32 + len(part["hist"])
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

    def limits(self):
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
                prices = [body.get(k) for k in ("input", "output", "cached")]
                if not all(type(p) in (int, float) and 0 <= p <= 10**6 for p in prices):
                    raise ValueError("价格必须是非负数字。")
                db.execute("INSERT OR REPLACE INTO prices VALUES(?,?,?,?)", (model, *prices))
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
            parts = []
            for day in range(int(start // 86400), math.ceil(end / 86400)):
                lo, hi = max(start, day * 86400), min(end, (day+1) * 86400)
                version = versions.get(day, 0) if hi-lo == 86400 else None
                for dims, part in self._slice(db, sql, [lo, hi, *params[2:]], step, offset, version):
                    parts.append(part)
                    for idx, name in enumerate(dims[:3]):
                        groups[idx].setdefault(name, []).append(part)
                    totals = series.setdefault(dims[3], Counter())
                    for name in ("requests", "tokens", "success"):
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
                    "series": [dict(bucket=t, **series[t]) for t in sorted(series)], "step": step}
