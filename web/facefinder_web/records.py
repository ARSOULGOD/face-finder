from dataclasses import dataclass

import numpy as np

from .db import Database
from .messages import Location


@dataclass
class Photo:
    photo: bytes
    face: bytes
    embedding: np.ndarray
    face_count: int


@dataclass
class SearchRecord:
    id: int
    name: str
    started_by: str
    started_at: int
    stopped_at: int | None
    phones: list[str] | None  # None means all phones
    photos: list[Photo]


@dataclass
class AlertRecord:
    id: int
    search_id: int
    user: str
    device: str
    score: float
    frame_seq: int
    t: int
    loc: Location


def _phones(c, search_id: int, all_phones: int) -> list[str] | None:
    if all_phones:
        return None
    return [r[0] for r in c.execute("SELECT username FROM search_phones WHERE search_id=? ORDER BY username",
                                    (search_id,))]


def _set_phones(c, search_id: int, phones: list[str] | None) -> None:
    c.execute("UPDATE searches SET all_phones=? WHERE id=?", (phones is None, search_id))
    c.execute("DELETE FROM search_phones WHERE search_id=?", (search_id,))
    c.executemany("INSERT INTO search_phones VALUES(?,?)", [(search_id, u) for u in phones or []])


class Records:
    def __init__(self, db: Database):
        self.db = db

    def start_search(self, name, started_by, photos: list[Photo], phones, now_ms) -> int:
        with self.db.transaction() as c:
            c.execute("UPDATE searches SET stopped_at=? WHERE stopped_at IS NULL", (now_ms,))
            sid = c.execute("INSERT INTO searches(name, started_by, started_at, all_phones) VALUES(?,?,?,0)",
                            (name, started_by, now_ms)).lastrowid
            _set_phones(c, sid, phones)
            c.executemany("INSERT INTO search_photos VALUES(?,?,?,?,?,?)",
                          [(sid, i, p.photo, p.face, np.asarray(p.embedding, np.float32).tobytes(), p.face_count)
                           for i, p in enumerate(photos)])
        return sid

    def stop_search(self, now_ms) -> None:
        with self.db.transaction() as c:
            c.execute("UPDATE searches SET stopped_at=? WHERE stopped_at IS NULL", (now_ms,))

    def set_phones(self, search_id, phones) -> None:
        with self.db.transaction() as c:
            _set_phones(c, search_id, phones)

    def active(self) -> SearchRecord | None:
        with self.db.transaction() as c:
            row = c.execute("SELECT id, name, started_by, started_at, stopped_at, all_phones FROM searches "
                            "WHERE stopped_at IS NULL").fetchone()
            if row is None:
                return None
            photos = [Photo(p, f, np.frombuffer(e, np.float32).copy(), n) for p, f, e, n in c.execute(
                "SELECT photo, face, embedding, face_count FROM search_photos WHERE search_id=? ORDER BY position",
                (row[0],))]
            return SearchRecord(*row[:5], _phones(c, row[0], row[5]), photos)

    def searches(self) -> list[dict]:
        with self.db.transaction() as c:
            rows = c.execute(
                "SELECT id, name, started_by, started_at, stopped_at, all_phones,"
                " (SELECT COUNT(*) FROM search_photos WHERE search_id=searches.id),"
                " (SELECT COUNT(*) FROM alerts WHERE search_id=searches.id)"
                " FROM searches ORDER BY id DESC").fetchall()
            return [{"id": i, "name": n, "startedBy": by, "startedAt": a, "stoppedAt": z,
                     "phones": _phones(c, i, allp), "photoCount": pc, "alertCount": ac}
                    for i, n, by, a, z, allp, pc, ac in rows]

    def photo(self, search_id, position, kind) -> bytes | None:
        if kind not in ("photo", "face"):
            raise ValueError(kind)
        with self.db.transaction() as c:
            row = c.execute(f"SELECT {kind} FROM search_photos WHERE search_id=? AND position=?",
                            (search_id, position)).fetchone()
        return row[0] if row else None

    def delete_search(self, search_id) -> bool:
        with self.db.transaction() as c:  # cascades remove phones, photos and alerts
            return c.execute("DELETE FROM searches WHERE id=?", (search_id,)).rowcount > 0

    def add_alert(self, search_id, user, device, score, frame_seq, t, loc: Location, snapshot) -> int:
        with self.db.transaction() as c:
            return c.execute(
                "INSERT INTO alerts(search_id, username, device, score, frame_seq, t, lat, lon, acc, snapshot)"
                " VALUES(?,?,?,?,?,?,?,?,?,?)",
                (search_id, user, device, score, frame_seq, t, loc.lat, loc.lon, loc.acc, snapshot)).lastrowid

    def alerts(self, search_id: int | None = None, limit: int = 200) -> list[AlertRecord]:
        where, args = ("WHERE search_id=?", (search_id,)) if search_id is not None else ("", ())
        with self.db.transaction() as c:
            rows = c.execute("SELECT id, search_id, username, device, score, frame_seq, t, lat, lon, acc "
                             f"FROM alerts {where} ORDER BY id DESC LIMIT ?", (*args, limit)).fetchall()
        return [AlertRecord(*r[:7], Location(*r[7:])) for r in rows]

    def alert_image(self, alert_id) -> bytes | None:
        with self.db.transaction() as c:
            row = c.execute("SELECT snapshot FROM alerts WHERE id=?", (alert_id,)).fetchone()
        return row[0] if row else None

    def log_location(self, user, device, t, loc: Location) -> None:
        with self.db.transaction() as c:
            c.execute("INSERT INTO locations(username, device, t, lat, lon, acc) VALUES(?,?,?,?,?,?)",
                      (user, device, t, loc.lat, loc.lon, loc.acc))

    def locations(self, user, limit: int = 100) -> list[dict]:
        with self.db.transaction() as c:
            rows = c.execute("SELECT device, t, lat, lon, acc FROM locations WHERE username=? "
                             "ORDER BY t DESC, id DESC LIMIT ?", (user, limit)).fetchall()
        return [dict(zip(("device", "t", "lat", "lon", "acc"), r)) for r in rows]

    def clear_locations(self, user: str | None) -> int:
        with self.db.transaction() as c:
            if user is None:
                return c.execute("DELETE FROM locations").rowcount
            return c.execute("DELETE FROM locations WHERE username=?", (user,)).rowcount
