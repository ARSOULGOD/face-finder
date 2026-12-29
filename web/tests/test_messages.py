import base64
import json

import pytest

from facefinder_web.messages import (
    Frame, Heartbeat, Location, Search, location_json, make_ack, make_search,
    parse_frame, parse_heartbeat, parse_status, topic, user_of)
from facefinder_web.settings import Settings

LOC = {"lat": 19.076, "lon": 72.8777, "acc": 15}


def frame_payload(**change):
    d = {"device": "d1", "search": 2, "seq": 7, "t": 1000,
         "jpeg": base64.b64encode(b"\xff\xd8x").decode(), "loc": LOC}
    d.update(change)
    return json.dumps(d).encode()


def test_topics():
    assert topic("search", "alice") == "ff/search/alice"
    assert user_of("ff/hb/bob") == ("hb", "bob")
    assert user_of("ff/admin/alerts") is None and user_of("ff/frames/a/b") is None


def test_parse_frame_valid():
    assert parse_frame(frame_payload()) == Frame(
        "d1", 2, 7, 1000, b"\xff\xd8x", Location(19.076, 72.8777, 15.0))


def test_parse_frame_null_accuracy():
    f = parse_frame(frame_payload(loc={"lat": 1, "lon": 2, "acc": None}))
    assert f.loc == Location(1.0, 2.0, None)


@pytest.mark.parametrize("change", [
    {"seq": "7"}, {"seq": True}, {"seq": -1}, {"device": ""}, {"device": "x" * 65},
    {"jpeg": "not base64!"}, {"jpeg": base64.b64encode(b"x" * 1_000_001).decode()},
    {"loc": None}, {"loc": {"lat": 91, "lon": 0}}, {"loc": {"lat": 0, "lon": 0, "acc": -1}},
    {"loc": {"lat": 0, "lon": 181, "acc": 1}}, {"loc": {"lat": float("nan"), "lon": 0, "acc": 1}},
    {"t": None}, {"search": None}, {"search": "2"}])
def test_parse_frame_rejects(change):
    assert parse_frame(frame_payload(**change)) is None


def test_parse_frame_rejects_non_json():
    assert parse_frame(b"\x00garbage") is None
    assert parse_frame(b"[1]") is None


def test_heartbeat_needs_location():
    assert parse_heartbeat(json.dumps({"device": "d1", "seq": 3, "t": 5, "loc": LOC}).encode()) == \
        Heartbeat("d1", 3, 5, Location(19.076, 72.8777, 15.0))
    assert parse_heartbeat(json.dumps({"device": "d1", "seq": 3, "t": 5}).encode()) is None
    assert parse_heartbeat(b"nope") is None


def test_status():
    assert parse_status(b'{"device":"d1","online":false}') is False
    assert parse_status(b'{"device":"d1","online":true}') is True
    assert parse_status(b'{"device":"d1"}') is None
    assert parse_status(b"junk") is None


def test_make_ack():
    assert json.loads(make_ack(3, 5000, Settings(), Search(2, "Shivi"))) == {
        "seq": 3, "t": 5000,
        "settings": {"frameMs": 500, "hbMs": 60000, "jpegQuality": 0.7},
        "search": {"id": 2, "name": "Shivi"}}
    assert json.loads(make_ack(None, 1, Settings(), None))["search"] is None


def test_make_search():
    assert json.loads(make_search(None, 9)) == {"search": None, "t": 9}
    assert json.loads(make_search(Search(1, "A"), 9)) == {"search": {"id": 1, "name": "A"}, "t": 9}


def test_location_json():
    assert location_json(None) is None
    assert location_json(Location(1.0, 2.0, None)) == {"lat": 1.0, "lon": 2.0, "acc": None}


HUGE = "1" + "0" * 400


def test_parsers_never_raise_on_hostile_numbers():
    for field in ("lat", "lon", "acc"):
        raw = ('{"device":"d","seq":1,"t":1,"loc":{"lat":1,"lon":1,"acc":1,"%s":%s}}' % (field, HUGE)).encode()
        assert parse_heartbeat(raw) is None
    f = ('{"device":"d","search":1,"seq":1,"t":1,"jpeg":"","loc":{"lat":1,"lon":1,"acc":%s}}' % HUGE).encode()
    assert parse_frame(f) is None


def test_parsers_never_raise_on_deep_nesting():
    deep = b"[" * 100_000
    assert parse_frame(deep) is None and parse_heartbeat(deep) is None and parse_status(deep) is None
