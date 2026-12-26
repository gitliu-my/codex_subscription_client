"""Optional loopback-only coordinator. Cross-host links use user-managed SSH tunnels."""

from __future__ import annotations

import http.client
import json
import math
import os
import queue
import re
import secrets
import sqlite3
import threading
import time
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .api_keys import ApiKeyRecord, ApiKeyStore
from .meter import Meter
from .metrics import OUTCOMES, ROUTES, WRITE_FIELDS, Observation, label


def hub_token(create=False):
    path = Path(os.environ.get("CSUB_HUB_TOKEN_FILE", "~/.codex_subscription/hub.token")).expanduser()
    if create and not path.exists():
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
            f.write(secrets.token_urlsafe(32))
    if path.stat().st_mode & 0o077 or path.is_symlink() or not path.is_file():
        raise ValueError("hub.token 需要是权限为 0600 的普通文件。")
    token = path.read_text().strip()
    if not re.fullmatch(r"[a-zA-Z0-9_-]{32,128}", token):
        raise ValueError("hub.token 格式无效。")
    return token


def node_name(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", value) or value == "local":
        raise ValueError("CSUB_NODE 需要唯一的节点名称，不能为 local。")
    return value


def _validate_event(event, node):
    if isinstance(event, dict):
        for name in WRITE_FIELDS:
            event.setdefault(name, None)  # Workers predating cache-write reporting.
    if not isinstance(event, dict) or event.keys() != Observation.__dataclass_fields__.keys():
        raise ValueError
    if event["route"] not in ROUTES or event["outcome"] not in OUTCOMES or event["node"] != node:
        raise ValueError
    if not re.fullmatch("[a-f0-9]{32}", event["rid"]):
        raise ValueError
    for k in ("key_id", "model", "actual", "effort", "reason"):
        if label(event[k]) != event[k]:
            raise ValueError
    for k in event.keys() - {"key_id", "model", "actual", "effort", "reason", "route",
                             "node", "rid", "outcome"}:
        v = event[k]
        if v is None and k in {"first_ms", "rate", "input_tokens", "output_tokens",
                              "cached", "reasoning", "total", *WRITE_FIELDS}:
            continue
        if type(v) not in (int, float) or not 0 <= v <= 10**14:
            raise ValueError
        if k not in ("at", "rate") and type(v) is not int:
            raise ValueError


class HubServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, port: int, store: ApiKeyStore, token: str, client=None):
        if len(token) < 32:
            raise ValueError("Hub token too short")
        super().__init__(("127.0.0.1", port), HubHandler)
        self.token = token
        self.meter = Meter(store, client)

    def server_close(self):
        super().server_close()
        self.meter.close()


class HubHandler(BaseHTTPRequestHandler):
    server: HubServer

    def log_message(self, *args):
        pass

    def do_POST(self):
        self.connection.settimeout(5)
        if not secrets.compare_digest(self.headers.get("Authorization", "").encode(),
                                      ("Bearer " + self.server.token).encode()):
            self.send_error(401)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 16384:
                raise ValueError
            body = json.loads(self.rfile.read(size))
            data = self._dispatch(body, node_name(body["node"]))
            encoded = json.dumps(data).encode()
        except (TypeError, KeyError, ValueError, OverflowError, RecursionError):
            self.send_error(400)
            return
        except (sqlite3.Error, OSError):
            self.send_error(503)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def _dispatch(self, body, node):
        meter = self.server.meter
        if self.path == "/heartbeat":
            stats = {k: body[k] for k in ("active", "waiting", "capacity", "uptime", "dropped")}
            if any(type(v) is not int or not 0 <= v < 10**12 for v in stats.values()):
                raise ValueError
            live = body.get("live", [])
            if not isinstance(live, list) or not all(re.fullmatch("[a-f0-9]{32}", v) for v in live):
                raise ValueError
            return {"drain": meter.heartbeat(node, stats, live)}
        if self.path == "/lookup":
            key = meter.lookup(body["fingerprint"])
            if key and not key.is_system:
                return {**asdict(key), "name": "", "prefix": ""}
            return None
        if self.path == "/usage":
            key = meter.lookup(body["fingerprint"])
            if (not key or key.is_system or key.id != body["key_id"]
                    or key.limits.get("expires_at", math.inf) <= time.time()):
                raise ValueError
            return meter.usage(key, body["days"])
        if self.path == "/admit":
            key = meter.lookup(body["fingerprint"])
            if not key or key.is_system or key.id != body["key_id"]:
                return {"reason": "revoked"}
            obs = Observation(key.id, body["route"], node, rid=body["rid"])
            if obs.route not in ROUTES or not re.fullmatch("[a-f0-9]{32}", obs.rid):
                raise ValueError
            if not key.allows(body["model"], body["effort"]):
                return {"reason": "revoked"}
            obs.model = label(body["model"])
            reason = meter.admit(key, obs)
            return {"reason": reason, "limited": obs.limited, "quota": obs.quota}
        if self.path == "/finish":
            event = body["event"]
            _validate_event(event, node)
            flags = [body[k] for k in ("admitted", "limited", "started")]
            if not all(type(x) is bool for x in flags):
                raise ValueError
            meter.submit(event, *flags)
            return {}
        raise ValueError


class RemoteMeter:
    """Workers never receive the hub's control key or synchronize its Keychain."""

    def __init__(self, port: int, node: str, token: str):
        if not 1 <= port <= 65535:
            raise ValueError("Invalid hub port")
        self.node = node_name(node)
        self.port = port
        self._token = token
        self._local = threading.local()
        self._stop = threading.Event()
        self._pending = queue.Queue(maxsize=2048)
        self._threads = []
        self.dropped = 0
        self._seen = -math.inf
        self.draining = False
        self._lock = threading.Lock()
        self._live = set()

    def _rpc(self, operation, **body):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=2)
        try:
            connection.request("POST", "/" + operation, json.dumps({**body, "node": self.node}),
                               {"Authorization": "Bearer " + self._token})
            response = connection.getresponse()
            if response.status != 200:
                raise OSError("Coordinator unavailable")
            value = json.loads(response.read())
            return value
        except (http.client.HTTPException, ValueError) as exc:
            raise OSError("Coordinator unavailable") from exc
        finally:
            connection.close()

    def healthy(self):
        return not self.draining and time.monotonic() - self._seen < 15

    def start_heartbeat(self, snapshot):
        def beat():
            while not self._stop.is_set():
                try:
                    with self._lock:
                        live = list(self._live)
                    self.draining = self._rpc("heartbeat", live=live, **snapshot())["drain"]
                    self._seen = time.monotonic()
                except OSError:
                    self._seen = -math.inf
                self._stop.wait(5)

        for task in (beat, self._retry):
            thread = threading.Thread(target=task, daemon=True)
            self._threads.append(thread)
            thread.start()

    def lookup(self, fingerprint):
        if self.draining:
            raise OSError("Node draining")
        try:
            data = self._rpc("lookup", fingerprint=fingerprint)
        except OSError:
            self._seen = -math.inf
            raise
        self._local.fingerprint = fingerprint
        return ApiKeyRecord(**data) if data else None

    def usage(self, key, days=None):
        return self._rpc("usage", key_id=key.id, fingerprint=self._local.fingerprint, days=days)

    def admit(self, key, obs):
        if not key.limits:
            obs.admitted = True
            return ""
        data = self._rpc("admit", rid=obs.rid, key_id=key.id, route=obs.route,
                         fingerprint=self._local.fingerprint, model=obs.model, effort=obs.effort)
        obs.admitted = not data["reason"]
        obs.quota = data.get("quota")
        obs.limited = data.get("limited", False)
        if obs.limited:
            with self._lock:
                self._live.add(obs.rid)
        return data["reason"]

    def finish(self, obs):
        with self._lock:
            self._live.discard(obs.rid)
        item = dict(event=obs.finish(), admitted=obs.admitted, limited=obs.limited,
                    started=obs.started)
        if obs.limited:
            try:
                self._rpc("finish", **item)
                return
            except OSError:
                pass
        try:
            self._pending.put_nowait(item)
        except queue.Full:
            self.dropped += 1

    def _retry(self):
        while not self._stop.is_set() or not self._pending.empty():
            try:
                item = self._pending.get(timeout=0.1)
            except queue.Empty:
                continue
            for wait in (0.2, 0.5, 1, 2, 4):
                try:
                    self._rpc("finish", **item)
                    break
                except OSError:
                    if self._stop.wait(wait):
                        self.dropped += 1
                        break
            else:
                self.dropped += 1
            self._pending.task_done()

    def close(self):
        self._stop.set()
        for thread in self._threads:
            thread.join(3)


def configured_meter() -> RemoteMeter | None:
    if "CSUB_HUB_PORT" not in os.environ and "CSUB_NODE" not in os.environ:
        return None
    return RemoteMeter(int(os.environ.get("CSUB_HUB_PORT", "0")),
                       os.environ.get("CSUB_NODE", ""), hub_token())
