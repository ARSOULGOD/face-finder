"""The server's core: phone liveness, location log, heartbeat acks. Matching joins in a later task."""
import json
import logging
import threading
import time
from typing import Callable

from .messages import (ADMIN_PHONES, make_ack, parse_frame, parse_heartbeat, parse_status,
                       topic, user_of)
from .phones import PhoneRegistry
from .records import Records
from .settings import Settings

log = logging.getLogger(__name__)


def now_ms() -> int:
    return int(time.time() * 1000)


class Engine:
    def __init__(self, matcher, publish: Callable[[str, bytes], None], records: Records,
                 phone_users: Callable[[], list[str]], clock: Callable[[], int] = now_ms):
        self.matcher = matcher
        self._publish = publish
        self._records = records
        self._phone_users = phone_users
        self._clock = clock
        self._lock = threading.Lock()
        self._settings = Settings()
        self._registry = PhoneRegistry()
        self._pending: dict = {}  # user -> newest unmatched Frame
        self._reported: list[tuple] = []  # (user, status) last sent to the admin
        self._stats: dict[str, list[int]] = {}  # user -> [frames, bytes] since the last tick
        self._last_tick = clock()

    @property
    def settings(self) -> Settings:
        return self._settings

    def set_settings(self, s: Settings) -> None:
        with self._lock:
            self._settings = s
            now = self._clock()
            for user in self._registry.online_users(now, s.hb_ms):
                self._publish(topic("ack", user), make_ack(None, now, s, self.search_for(user)))

    def search_for(self, user: str):
        return None  # Task 8

    def phones(self) -> list[dict]:
        with self._lock:
            return self._snapshot()

    def _snapshot(self) -> list[dict]:
        return self._registry.snapshot(self._phone_users(), self._clock(), self._settings.hb_ms)

    def _report_phones(self) -> None:
        snap = self._snapshot()
        self._reported = [(p["user"], p["status"]) for p in snap]
        self._publish(ADMIN_PHONES, json.dumps({"phones": snap}).encode())

    def on_message(self, t: str, payload: bytes) -> None:
        try:  # runs on paho's network thread: nothing may escape
            self._handle(t, payload)
        except Exception:
            log.exception("dropped message on %s", t)

    def _handle(self, t: str, payload: bytes) -> None:
        parsed = user_of(t)
        if parsed is None:
            return
        kind, user = parsed
        if kind not in ("hb", "frames", "status") or user not in self._phone_users():
            return
        with self._lock:
            now = self._clock()
            if kind == "hb":
                hb = parse_heartbeat(payload)
                if hb is None:
                    return
                self._registry.heartbeat(user, hb.device, now, hb.loc)
                self._records.log_location(user, hb.device, now, hb.loc)
                self._publish(topic("ack", user),
                              make_ack(hb.seq, now, self._settings, self.search_for(user)))
                self._report_phones()
            elif kind == "frames":
                f = parse_frame(payload)
                if f is None:
                    return
                self._registry.frame(user, f.device, f.seq, f.loc)
                self._pending[user] = f
                s = self._stats.setdefault(user, [0, 0])
                s[0] += 1
                s[1] += len(f.jpeg)
            elif parse_status(payload) is False:
                self._registry.offline(user)
                self._report_phones()

    def tick(self) -> None:
        with self._lock:
            now = self._clock()
            elapsed = max((now - self._last_tick) / 1000, 0.001)
            self._last_tick = now
            for user in self._registry.online_users(now, self._settings.hb_ms):
                n, size = self._stats.get(user, (0, 0))
                log.info("%s: %.1f frames/s, %.0f KB/frame", user, n / elapsed, size / n / 1024 if n else 0)
            self._stats.clear()
            if [(p["user"], p["status"]) for p in self._snapshot()] != self._reported:
                self._report_phones()
