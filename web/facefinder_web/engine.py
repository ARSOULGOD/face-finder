"""The server's core: phone liveness, searches, per-phone matching and alerts."""
import json
import logging
import threading
import time
from typing import Callable

from .facemath import photo_summary
from .matcher import annotate, decode_jpeg, encode_jpeg
from .messages import (ADMIN_ALERTS, ADMIN_PHONES, Search, location_json, make_ack, make_search,
                       parse_frame, parse_heartbeat, parse_status, topic, user_of)
from .phones import PhoneRegistry
from .records import AlertRecord, Photo, Records, SearchRecord
from .settings import Settings
from .tracker import PhoneTracker

log = logging.getLogger(__name__)

MAX_PHOTOS = 5
MAX_PHOTO_BYTES = 10 * 1024 * 1024
USERS_TTL_MS = 1000  # phone_users() hits SQLite; frames arrive at several per second


def now_ms() -> int:
    return int(time.time() * 1000)


def alert_json(a: AlertRecord, name: str) -> tuple[dict, dict]:
    """(phone alert, admin alert) as sent on MQTT; the admin API lists the same admin shape."""
    phone = {"id": a.id, "name": name, "score": a.score, "frameSeq": a.frame_seq, "t": a.t}
    return phone, {**phone, "searchId": a.search_id, "user": a.user, "device": a.device,
                   "loc": location_json(a.loc), "image": f"/api/alerts/{a.id}/image"}


class Engine:
    def __init__(self, matcher, publish: Callable[[str, bytes], None], records: Records,
                 phone_users: Callable[[], list[str]], clock: Callable[[], int] = now_ms,
                 settings: Settings | None = None):
        self.matcher = matcher
        self._publish = publish
        self._records = records
        self._phone_users = phone_users
        self._clock = clock
        self._lock = threading.Lock()
        self._settings = settings or Settings()  # the default threshold comes from model.env
        self._registry = PhoneRegistry()
        self._pending: dict = {}  # user -> newest unmatched Frame
        self._reported: list[tuple] = []  # (user, status) last sent to the admin
        self._stats: dict[str, list[int]] = {}  # user -> [frames, bytes] since the last tick
        self._last_tick = clock()
        self._users: set[str] = set()
        self._users_at: int | None = None
        self._active: SearchRecord | None = records.active()
        self._tracker = PhoneTracker()
        self._wake = threading.Event()
        self._matched = 0  # frames matched since the last tick

    @property
    def settings(self) -> Settings:
        return self._settings

    def set_settings(self, s: Settings) -> None:
        with self._lock:
            self._settings = s
            now = self._clock()
            for user in self._registry.online_users(now, s.hb_ms):
                self._publish(topic("ack", user), make_ack(None, now, s, self.search_for(user)))

    def _phone_set(self, fresh: bool = False) -> set[str]:
        now = self._clock()
        if fresh or self._users_at is None or now - self._users_at >= USERS_TTL_MS:
            self._users, self._users_at = set(self._phone_users()), now
        return self._users

    @property
    def active(self) -> SearchRecord | None:
        return self._active

    def search_for(self, user: str) -> Search | None:
        s = self._active
        if s is None or user not in self._phone_set() or (s.phones is not None and user not in s.phones):
            return None
        return Search(s.id, s.name)

    def _check_phones(self, phones: list[str] | None) -> list[str] | None:
        if phones is None:
            return None
        if not phones:
            raise ValueError("Pick at least one phone.")
        known = self._phone_set(fresh=True)
        for u in phones:
            if u not in known:
                raise ValueError(f"Unknown phone: {u}")
        return sorted(set(phones))

    def _search_changed(self) -> None:  # call with the lock held
        self._tracker.reset()
        now = self._clock()
        for u in sorted(self._phone_set(fresh=True)):
            self._publish(topic("search", u), make_search(self.search_for(u), now))

    def start_search(self, name: str, photos: list[bytes], phones: list[str] | None,
                     started_by: str) -> tuple[int, str | None]:
        name = name.strip()
        if not name:
            raise ValueError("Type the person's name.")
        if len(photos) > MAX_PHOTOS:
            raise ValueError("Pick at most 5 photos.")
        if any(len(p) > MAX_PHOTO_BYTES for p in photos):
            raise ValueError("Each photo must be under 10 MB.")
        phones = self._check_phones(phones)
        picked = []  # matching runs outside the lock: it is slow
        for raw in photos:
            img = decode_jpeg(raw)
            ref = None if img is None else self.matcher.reference(img)
            if len(photos) == 1 and ref is None:
                raise ValueError("Couldn't open that photo. Try another one." if img is None
                                 else "No face found in this photo. Try another one.")
            if ref is not None:
                embedding, crop, count = ref
                picked.append(Photo(raw, encode_jpeg(crop), embedding, count))
        if not picked:
            raise ValueError("None of these photos had a usable face. Try others.")
        with self._lock:
            sid = self._records.start_search(name, started_by, picked, phones, self._clock())
            self._active = self._records.active()
            self._search_changed()
        return sid, photo_summary(len(photos), [p.face_count for p in picked])

    def set_phones(self, phones: list[str] | None) -> None:
        phones = self._check_phones(phones)
        with self._lock:
            if self._active is None:
                raise ValueError("No search is running.")
            self._records.set_phones(self._active.id, phones)
            self._active = self._records.active()
            self._search_changed()

    def stop_search(self) -> None:
        with self._lock:
            if self._active is None:
                return
            self._records.stop_search(self._clock())
            self._active = None
            self._search_changed()

    def start(self) -> None:
        threading.Thread(target=self._work, daemon=True).start()

    def _work(self) -> None:
        while True:
            self._wake.wait()
            self._wake.clear()
            try:
                self.process_pending()
            except Exception:
                log.exception("matching failed")

    def process_pending(self) -> int:
        """Match each phone's newest waiting frame. Returns how many frames were matched."""
        with self._lock:
            frames, self._pending = self._pending, {}
            search, threshold = self._active, self._settings.threshold
            frames = {u: f for u, f in frames.items()
                      if search is not None and f.search == search.id and self.search_for(u) is not None}
        if search is None:
            return 0
        refs = [p.embedding for p in search.photos]
        done = 0
        for user, f in frames.items():
            try:
                img = decode_jpeg(f.jpeg)
                if img is None:
                    continue
                hits = self.matcher.search(img, refs)
                done += 1
                best = max(hits, key=lambda h: h.similarity, default=None)
                if best is not None:
                    log.info("%s frame %d: best %.2f", user, f.seq, best.similarity)
                is_hit = best is not None and best.similarity >= threshold
                snapshot = annotate(img, best, search.name) if is_hit else None
                self._record(search, user, f, is_hit, best, snapshot)
            except Exception:
                log.exception("dropped frame %s from %s", f.seq, user)
        with self._lock:
            self._matched += done
        return done

    def _record(self, search, user, f, is_hit, best, snapshot) -> None:
        with self._lock:
            if self._active is None or self._active.id != search.id or self.search_for(user) is None:  # search or phones changed while matching
                return
            now = self._clock()
            if not self._tracker.update(user, is_hit, now):
                return
            score = float(best.similarity)
            aid = self._records.add_alert(search.id, user, f.device, score, f.seq, now, f.loc, snapshot)
            phone, admin = alert_json(AlertRecord(aid, search.id, user, f.device, score, f.seq, now, f.loc),
                                      search.name)
            self._publish(topic("alert", user), json.dumps(phone).encode())
            self._publish(ADMIN_ALERTS, json.dumps(admin).encode())

    def phones(self) -> list[dict]:
        with self._lock:
            return self._snapshot()

    def _snapshot(self) -> list[dict]:
        return self._registry.snapshot(sorted(self._phone_set()), self._clock(), self._settings.hb_ms)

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
        if kind not in ("hb", "frames", "status") or user not in self._phone_set():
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
                self._wake.set()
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
            if self._matched:
                log.info("matched %.1f frames/s", self._matched / elapsed)
            self._matched = 0
            if [(p["user"], p["status"]) for p in self._snapshot()] != self._reported:
                self._report_phones()
