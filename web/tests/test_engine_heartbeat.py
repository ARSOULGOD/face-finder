import json

import pytest

from facefinder_web.db import Database
from facefinder_web.engine import Engine
from facefinder_web.messages import Location
from facefinder_web.records import Records
from facefinder_web.settings import Settings

NOW = 1_000_000
LOC = {"lat": 12.5, "lon": 77.25, "acc": 8.0}


class Clock:
    def __init__(self): self.t = NOW
    def __call__(self): return self.t
    def advance(self, ms): self.t += ms


def hb(seq=1, loc=LOC, device="d1"):
    return json.dumps({"device": device, "seq": seq, "t": 5, "loc": loc}).encode()


def decoded(sent):
    return [(t, json.loads(p)) for t, p in sent]


def last_phones(sent):
    return [p for t, p in decoded(sent) if t == "ff/admin/phones"][-1]["phones"]


@pytest.fixture
def clock(): return Clock()
@pytest.fixture
def sent(): return []
@pytest.fixture
def rec(tmp_path): return Records(Database(tmp_path / "t.db"))


@pytest.fixture
def engine(sent, rec, clock):
    return Engine(None, lambda t, p: sent.append((t, p)), rec, lambda: ["alice", "bob"], clock)


def test_heartbeat_gets_ack_logs_location_and_updates_admin(engine, sent, rec):
    engine.on_message("ff/hb/alice", hb(seq=4))
    assert ("ff/ack/alice", {"seq": 4, "t": NOW, "settings": {"frameMs": 500, "hbMs": 60000, "jpegQuality": 0.7},
                             "search": None}) in decoded(sent)
    assert rec.locations("alice")[0]["lat"] == LOC["lat"]
    phones = last_phones(sent)
    assert phones[0]["status"] == "online" and phones[1]["status"] == "offline"


def test_last_will_marks_offline(engine, sent):
    engine.on_message("ff/hb/alice", hb())
    engine.on_message("ff/status/alice", json.dumps({"device": "d1", "online": False}).encode())
    assert engine.phones()[0]["status"] == "offline"
    assert last_phones(sent)[0]["status"] == "offline"


def test_tick_reports_lost_once(engine, sent, clock):
    engine.on_message("ff/hb/alice", hb()); sent.clear(); clock.advance(125_001)
    engine.tick(); engine.tick()
    assert [t for t, _ in sent] == ["ff/admin/phones"]


def test_settings_change_pushes_ack_to_online_phones_only(engine, sent, clock):
    engine.on_message("ff/hb/alice", hb()); sent.clear(); clock.advance(10)
    engine.set_settings(Settings(frame_ms=1000))
    acks = [(t, p) for t, p in decoded(sent) if t.startswith("ff/ack/")]
    assert acks == [("ff/ack/alice", {"seq": None, "t": NOW + 10,
                    "settings": {"frameMs": 1000, "hbMs": 60000, "jpegQuality": 0.7}, "search": None})]
    assert engine.settings.frame_ms == 1000


def test_frame_updates_registry_and_pending(engine, sent):
    f = json.dumps({"device": "d1", "search": 1, "seq": 7, "t": 5, "jpeg": "AAAA", "loc": LOC}).encode()
    engine.on_message("ff/frames/alice", f)
    assert engine.phones()[0]["lastFrameSeq"] == 7 and engine._pending["alice"].seq == 7
    assert sent == []


def test_bad_messages_ignored(engine, sent, rec):
    no_loc = json.dumps({"device": "d1", "seq": 1, "t": 5}).encode()
    for t, p in [("ff/hb/alice", b"junk"), ("ff/hb/alice", no_loc), ("ff/other/alice", b"{}"),
                 ("ff/frames/alice", b"{}"), ("ff/hb/mallory", hb()), ("junk", b"")]:
        engine.on_message(t, p)
    assert sent == [] and rec.locations("alice") == []
