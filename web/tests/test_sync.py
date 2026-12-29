from facefinder_web.broker_admin import sync_broker
from facefinder_web.db import Database
from facefinder_web.users import UserStore


def test_sync_broker_order(tmp_path, recording_broker):
    store = UserStore(Database(tmp_path / "t.db"))
    alice = store.add("alice", "alicepass", "phone")
    boss = store.add("boss", "bosspass", "admin")
    sync_broker(recording_broker, store, "srvpw")
    calls = recording_broker.calls
    assert calls[0] == ("ensure_setup", "srvpw")
    assert sorted(calls[1:]) == sorted([("put_user", "alice", alice.broker_password, "phone"),
                                        ("put_user", "boss", boss.broker_password, "admin")])
