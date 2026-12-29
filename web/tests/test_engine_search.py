import base64
import json

import numpy as np
import pytest

from facefinder_web.db import Database
from facefinder_web.engine import Engine
from facefinder_web.matcher import FaceHit, decode_jpeg, encode_jpeg
from facefinder_web.facemath import Box
from facefinder_web.messages import Location
from facefinder_web.records import Records
from facefinder_web.settings import Settings

NOW = 1_000_000
LOC = {"lat": 19.076, "lon": 72.8777, "acc": 15.0}
PHONES = ["alice", "bob", "carol"]


def pic(seq=0):
    """A tiny real JPEG; its brightness carries the frame seq so the stub can tell frames apart."""
    return encode_jpeg(np.full((16, 16, 3), seq * 20, np.uint8))


class StubMatcher:
    def __init__(self):
        self.refs = []  # scripted reference() results, one per call
        self.hits = []  # scripted search() results; empty list left -> no faces
        self.seen = []

    def reference(self, image):
        r = self.refs.pop(0) if self.refs else (np.ones(512, np.float32), np.zeros((8, 8, 3), np.uint8), 1)
        return r

    def search(self, image, refs):
        self.seen.append(round(float(image.mean()) / 20))
        return self.hits.pop(0) if self.hits else []


def hit(score=0.71):
    return [FaceHit(Box(np.float32(2), np.float32(2), np.float32(10), np.float32(10)), score)]


class Clock:
    def __init__(self): self.t = NOW
    def __call__(self): return self.t


def frame(engine, user, search, seq, jpeg=None):
    jpeg = pic(seq) if jpeg is None else jpeg
    engine.on_message(f"ff/frames/{user}", json.dumps({
        "device": "d1", "search": search, "seq": seq, "t": 5, "loc": LOC,
        "jpeg": base64.b64encode(jpeg).decode()}).encode())


def decoded(sent):
    return [(t, json.loads(p)) for t, p in sent]


def payload_of(sent, topic):
    return [p for t, p in decoded(sent) if t == topic][-1]


@pytest.fixture
def sent(): return []
@pytest.fixture
def stub(): return StubMatcher()
@pytest.fixture
def rec(tmp_path): return Records(Database(tmp_path / "t.db"))
@pytest.fixture
def clock(): return Clock()


@pytest.fixture
def engine(stub, sent, rec, clock):
    return Engine(stub, lambda t, p: sent.append((t, p)), rec, lambda: PHONES, clock)


@pytest.fixture
def jpeg(): return pic(0)


def test_search_goes_only_to_chosen_phones(engine, sent, jpeg):
    sid, _ = engine.start_search("Shivi", [jpeg], ["alice"], "boss")
    assert payload_of(sent, "ff/search/alice") == {"search": {"id": sid, "name": "Shivi"}, "t": NOW}
    assert payload_of(sent, "ff/search/bob")["search"] is None
    assert payload_of(sent, "ff/search/carol")["search"] is None


def test_all_phones_includes_everyone(engine, sent, jpeg):
    sid, _ = engine.start_search("Shivi", [jpeg], None, "boss")
    for u in PHONES:
        assert payload_of(sent, f"ff/search/{u}")["search"]["id"] == sid


def test_changing_phones(engine, sent, jpeg):
    sid, _ = engine.start_search("Shivi", [jpeg], ["alice"], "boss")
    engine.set_phones(["bob"])
    assert payload_of(sent, "ff/search/alice")["search"] is None
    assert payload_of(sent, "ff/search/bob")["search"]["id"] == sid


def test_set_phones_without_search(engine):
    with pytest.raises(ValueError, match="No search is running."):
        engine.set_phones(["bob"])


def test_stop(engine, sent, jpeg):
    engine.start_search("Shivi", [jpeg], None, "boss")
    engine.stop_search()
    for u in PHONES:
        assert payload_of(sent, f"ff/search/{u}")["search"] is None
    assert engine.active is None


def test_ack_carries_this_phones_search(engine, sent, jpeg):
    sid, _ = engine.start_search("Shivi", [jpeg], ["alice"], "boss")
    hb = json.dumps({"device": "d", "seq": 1, "t": 5, "loc": LOC}).encode()
    engine.on_message("ff/hb/alice", hb)
    engine.on_message("ff/hb/bob", hb)
    assert payload_of(sent, "ff/ack/alice")["search"] == {"id": sid, "name": "Shivi"}
    assert payload_of(sent, "ff/ack/bob")["search"] is None


def test_alert_reaches_finder_and_admin_and_is_stored(engine, sent, rec, stub, jpeg):
    sid, _ = engine.start_search("Shivi", [jpeg], None, "boss")
    for seq in (1, 2, 3):
        stub.hits.append(hit(0.71))
        frame(engine, "alice", sid, seq)
        engine.process_pending()
    a = rec.alerts(sid)[0]
    assert ("ff/alert/alice", {"id": a.id, "name": "Shivi", "score": 0.71, "frameSeq": 3, "t": NOW}) in decoded(sent)
    admin = payload_of(sent, "ff/admin/alerts")
    assert admin["searchId"] == sid and admin["user"] == "alice" and admin["image"] == f"/api/alerts/{a.id}/image"
    assert admin["loc"] == LOC and admin["device"] == "d1"
    assert rec.alert_image(a.id).startswith(b"\xff\xd8") and a.loc == Location(19.076, 72.8777, 15.0)
    assert not any(t.startswith("ff/alert/") and t != "ff/alert/alice" for t, _ in sent)
    assert len(rec.alerts(sid)) == 1


def three_hits(engine, stub, user, sid):
    for seq in (1, 2, 3):
        stub.hits.append(hit())
        frame(engine, user, sid, seq)
        engine.process_pending()


def test_phone_outside_search_never_alerts(engine, rec, stub, jpeg):
    sid, _ = engine.start_search("Shivi", [jpeg], ["alice"], "boss")
    three_hits(engine, stub, "bob", sid)
    assert stub.seen == [] and rec.alerts(sid) == []


def test_old_search_frames_dropped(engine, rec, stub, jpeg):
    a, _ = engine.start_search("A", [jpeg], None, "boss")
    b, _ = engine.start_search("B", [jpeg], None, "boss")
    three_hits(engine, stub, "alice", a)
    assert stub.seen == [] and rec.alerts(a) == [] and rec.alerts(b) == []


def test_no_search_drops_frames(engine, stub):
    three_hits(engine, stub, "alice", 1)
    assert stub.seen == []


def test_new_search_clears_history(engine, rec, stub, jpeg):
    a, _ = engine.start_search("A", [jpeg], None, "boss")
    for seq in (1, 2):
        stub.hits.append(hit()); frame(engine, "alice", a, seq); engine.process_pending()
    b, _ = engine.start_search("B", [jpeg], None, "boss")
    stub.hits.append(hit()); frame(engine, "alice", b, 3); engine.process_pending()
    assert rec.alerts(b) == []


def test_only_newest_waiting_frame_is_matched(engine, stub, jpeg):
    sid, _ = engine.start_search("A", [jpeg], None, "boss")
    frame(engine, "alice", sid, 1)
    frame(engine, "alice", sid, 2)
    assert engine.process_pending() == 1
    assert stub.seen == [2]


def test_bad_jpeg_does_not_stop_matching(engine, stub, jpeg):
    sid, _ = engine.start_search("A", [jpeg], None, "boss")
    frame(engine, "alice", sid, 1, jpeg=b"junk")
    frame(engine, "bob", sid, 2)
    engine.process_pending()
    assert stub.seen == [2]


def test_matcher_error_does_not_stop_matching(engine, stub, jpeg):
    sid, _ = engine.start_search("A", [jpeg], None, "boss")
    real = stub.search
    stub.search = lambda image, refs: (_ for _ in ()).throw(RuntimeError("boom"))
    frame(engine, "alice", sid, 1)
    engine.process_pending()
    stub.search = real
    frame(engine, "alice", sid, 2)
    engine.process_pending()
    assert stub.seen == [2]


def test_threshold_from_settings(engine, rec, stub, jpeg):
    sid, _ = engine.start_search("A", [jpeg], None, "boss")
    engine.set_settings(Settings(threshold=0.8))
    three_hits(engine, stub, "alice", sid)
    assert rec.alerts(sid) == []


def test_search_survives_restart(engine, rec, jpeg, sent):
    sid, _ = engine.start_search("A", [jpeg], ["alice"], "boss")
    e2 = Engine(StubMatcher(), lambda t, p: None, rec, lambda: PHONES)
    assert e2.search_for("alice").id == sid and e2.search_for("bob") is None


def test_removed_phone_user_not_in_search(rec, stub, jpeg, clock):
    users = ["alice", "bob"]
    e = Engine(stub, lambda t, p: None, rec, lambda: list(users), clock)
    e.start_search("A", [jpeg], ["alice", "bob"], "boss")
    users.remove("bob")
    assert e.search_for("bob") is not None  # cached for up to a second
    clock.t += 1500
    assert e.search_for("bob") is None and e.search_for("alice") is not None


@pytest.mark.parametrize("photos,refs,error", [
    ([b"junk"], [], "Couldn't open that photo. Try another one."),
    ([pic(0)], [None], "No face found in this photo. Try another one."),
    ([pic(0), pic(0)], [None, None], "None of these photos had a usable face. Try others."),
    ([pic(0)] * 6, [], "Pick at most 5 photos."),
    ([b"x" * (10 * 1024 * 1024 + 1)], [], "Each photo must be under 10 MB.")])
def test_search_photo_errors(engine, stub, photos, refs, error):
    stub.refs = list(refs)
    with pytest.raises(ValueError, match=error.replace(".", r"\.")):
        engine.start_search("A", photos, None, "boss")
    assert engine.active is None


def test_empty_name(engine, jpeg):
    with pytest.raises(ValueError, match="Type the person's name."):
        engine.start_search("  ", [jpeg], None, "boss")


@pytest.mark.parametrize("phones,error", [([], "Pick at least one phone."),
                                          (["zed"], "Unknown phone: zed"), (["boss"], "Unknown phone: boss")])
def test_phone_errors(engine, jpeg, phones, error):
    with pytest.raises(ValueError, match=error):
        engine.start_search("A", [jpeg], phones, "boss")


def test_search_note(engine, stub, jpeg):
    face = np.zeros((8, 8, 3), np.uint8)
    e = np.ones(512, np.float32)
    stub.refs = [(e, face, 1), (e, face, 2), None]
    sid, note = engine.start_search("A", [jpeg] * 3, None, "boss")
    assert note == ("Using 2 of 3 photos; 1 had no face or couldn't be opened.\n"
                    "1 photo had several faces; using the largest one.")
    assert len(engine.active.photos) == 2


def test_phone_dropped_mid_match_cannot_alert(engine, rec, stub, jpeg, monkeypatch):
    sid, _ = engine.start_search("A", [jpeg], None, "boss")
    updates = []
    monkeypatch.setattr(engine._tracker, "update", lambda *a: updates.append(a) or True)
    real = stub.search
    stub.search = lambda image, refs: (engine.set_phones(["bob"]), real(image, refs))[1]  # admin edits mid-match
    stub.hits.append(hit())
    frame(engine, "alice", sid, 1)
    engine.process_pending()
    assert updates == [] and rec.alerts(sid) == []
