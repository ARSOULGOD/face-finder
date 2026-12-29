from facefinder_web.messages import Location
from facefinder_web.phones import PhoneRegistry, phone_status

L = Location(1.0, 2.0, 5.0)


def test_status_window():
    assert phone_status(125_000, 0, 60_000, False) == "online"
    assert phone_status(125_001, 0, 60_000, False) == "lost"
    assert phone_status(1, 0, 60_000, True) == "offline"
    assert phone_status(1, None, 60_000, False) == "offline"


def test_heartbeat_after_offline_is_online():
    r = PhoneRegistry()
    r.heartbeat("a", "d", 1000, L)
    r.offline("a")
    assert r.snapshot(["a"], 1000, 60_000)[0]["status"] == "offline"
    r.heartbeat("a", "d", 2000, L)
    assert r.snapshot(["a"], 2000, 60_000)[0]["status"] == "online"


def test_snapshot_covers_every_user():
    r = PhoneRegistry()
    r.heartbeat("alice", "d1", 1000, L)
    r.frame("alice", "d1", 9, Location(3.0, 4.0, None))
    assert r.snapshot(["bob", "alice"], 2000, 60_000) == [
        {"user": "alice", "device": "d1", "status": "online", "lastHb": 1000,
         "lastFrameSeq": 9, "loc": {"lat": 3.0, "lon": 4.0, "acc": None}},
        {"user": "bob", "device": None, "status": "offline", "lastHb": None,
         "lastFrameSeq": None, "loc": None}]


def test_online_users():
    r = PhoneRegistry()
    r.heartbeat("a", "d", 0, L)
    r.heartbeat("b", "d", 0, L)
    r.offline("b")
    assert r.online_users(1000, 60_000) == ["a"]
    assert r.online_users(200_000, 60_000) == []
