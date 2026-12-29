import numpy as np
import pytest

from facefinder_web.db import Database
from facefinder_web.messages import Location
from facefinder_web.records import Photo, Records

LOC = Location(12.5, 77.25, 8.0)


@pytest.fixture
def rec(tmp_path):
    return Records(Database(tmp_path / "t.db"))


def photo():
    return Photo(b"p", b"f", np.arange(512, dtype=np.float32), 2)


def start(rec, name="A", phones=None, now=1000):
    return rec.start_search(name, "boss", [photo()], phones, now)


def test_search_numbers_never_reused(rec):
    a = start(rec, "A")
    rec.delete_search(a)
    b = start(rec, "B")
    assert b > a


def test_starting_stops_previous(rec):
    start(rec, "A")
    start(rec, "B")
    assert rec.searches()[1]["stoppedAt"] is not None
    assert rec.searches()[0]["stoppedAt"] is None


def test_active_round_trip(rec):
    sid = rec.start_search("Shivi", "boss", [photo()], ["alice"], 1000)
    a = rec.active()
    assert a.id == sid and a.name == "Shivi" and a.started_by == "boss" and a.started_at == 1000
    assert a.phones == ["alice"] and a.stopped_at is None
    p = a.photos[0]
    assert np.array_equal(p.embedding, np.arange(512, dtype=np.float32))
    assert (p.photo, p.face, p.face_count) == (b"p", b"f", 2)


def test_all_phones_is_none(rec):
    start(rec, phones=None)
    assert rec.active().phones is None
    assert rec.searches()[0]["phones"] is None


def test_set_phones(rec):
    sid = start(rec, phones=["alice"])
    rec.set_phones(sid, ["bob"])
    assert rec.active().phones == ["bob"]
    rec.set_phones(sid, None)
    assert rec.active().phones is None


def test_stop(rec):
    start(rec)
    rec.stop_search(5)
    assert rec.active() is None
    assert rec.searches()[0]["stoppedAt"] == 5


def test_searches_summary(rec):
    sid = start(rec, phones=["alice"])
    rec.add_alert(sid, "alice", "d", 0.8, 1, 10, LOC, b"x")
    s = rec.searches()[0]
    assert s == {"id": sid, "name": "A", "startedBy": "boss", "startedAt": 1000, "stoppedAt": None,
                 "phones": ["alice"], "photoCount": 1, "alertCount": 1}


def test_alerts_newest_first_and_filtered(rec):
    a = start(rec, "A")
    b = start(rec, "B")
    i1 = rec.add_alert(a, "alice", "d", 0.8, 1, 10, LOC, b"x")
    i2 = rec.add_alert(b, "bob", "d", 0.7, 2, 20, Location(1, 2, None), b"y")
    assert [x.id for x in rec.alerts()] == [i2, i1]
    assert [x.id for x in rec.alerts(a)] == [i1]
    got = rec.alerts(b)[0]
    assert (got.user, got.device, got.score, got.frame_seq, got.t) == ("bob", "d", 0.7, 2, 20)
    assert got.loc == Location(1, 2, None)
    assert len(rec.alerts(limit=1)) == 1


def test_alert_image(rec):
    sid = start(rec)
    aid = rec.add_alert(sid, "alice", "d", 0.8, 1, 10, LOC, b"\xff\xd8z")
    assert rec.alert_image(aid) == b"\xff\xd8z"
    assert rec.alert_image(999) is None


def test_photo_kinds(rec):
    sid = start(rec)
    assert rec.photo(sid, 0, "photo") == b"p"
    assert rec.photo(sid, 0, "face") == b"f"
    assert rec.photo(sid, 1, "photo") is None
    with pytest.raises(ValueError):
        rec.photo(sid, 0, "embedding")


def test_delete_search_removes_photos_and_alerts(rec):
    sid = start(rec)
    aid = rec.add_alert(sid, "alice", "d", 0.8, 1, 10, LOC, b"x")
    assert rec.delete_search(sid) is True
    assert rec.photo(sid, 0, "photo") is None and rec.alert_image(aid) is None
    assert rec.searches() == []
    assert rec.delete_search(sid) is False


def test_delete_running_search_stops_it(rec):
    sid = start(rec)
    rec.delete_search(sid)
    assert rec.active() is None


def test_locations(rec):
    for t in (1, 2, 3):
        rec.log_location("alice", "d", t, LOC)
    rec.log_location("bob", "d", 4, LOC)
    got = rec.locations("alice", limit=2)
    assert [g["t"] for g in got] == [3, 2]
    assert got[0] == {"device": "d", "t": 3, "lat": 12.5, "lon": 77.25, "acc": 8.0}
    assert rec.clear_locations("alice") == 3
    assert rec.clear_locations(None) == 1


def test_survives_reopen(tmp_path):
    p = tmp_path / "t.db"
    r1 = Records(Database(p))
    sid = start(r1)
    r1.log_location("alice", "d", 1, LOC)
    r2 = Records(Database(p))
    assert r2.active().id == sid and len(r2.locations("alice")) == 1
