import json

import pytest
from fastapi.testclient import TestClient

from facefinder_web.app import create_app
from facefinder_web.config import load_or_create
from facefinder_web.db import Database
from facefinder_web.engine import Engine
from facefinder_web.messages import Location
from facefinder_web.records import Records
from facefinder_web.settings import Settings
from facefinder_web.users import UserStore
from test_engine_search import LOC, StubMatcher, frame, hit, pic


@pytest.fixture
def store(tmp_path):
    s = UserStore(Database(tmp_path / "t.db"))
    s.add("boss", "bosspass", "admin")
    for u in ("alice", "bob"):
        s.add(u, u + "pass", "phone")
    return s


@pytest.fixture
def rec(store): return Records(store.db)
@pytest.fixture
def stub(): return StubMatcher()


@pytest.fixture
def engine(stub, rec, store): return Engine(stub, lambda t, p: None, rec, store.phone_users)


def make_client(tmp_path, store, rec, engine, broker, user, url=None):
    c = TestClient(create_app(load_or_create(tmp_path), store, rec, engine, broker, url),
                   base_url="https://testserver")
    c.post("/login", data={"username": user, "password": user + "pass"}, follow_redirects=False)
    return c


@pytest.fixture
def admin_client(tmp_path, store, rec, engine, recording_broker):
    return make_client(tmp_path, store, rec, engine, recording_broker, "boss")


@pytest.fixture
def admin_client_with_url(tmp_path, store, rec, engine, recording_broker):
    return make_client(tmp_path, store, rec, engine, recording_broker, "boss", "https://x.trycloudflare.com")


@pytest.fixture
def phone_client(tmp_path, store, rec, engine, recording_broker):
    return make_client(tmp_path, store, rec, engine, recording_broker, "alice")


def start(c, name="Shivi", phones="all", photos=2):
    return c.post("/api/search", data={"name": name, "phones": phones},
                  files=[("photos", (f"p{i}.jpg", pic(i), "image/jpeg")) for i in range(photos)])


@pytest.mark.parametrize("method,url", [("get", "/api/users"), ("post", "/api/users"), ("delete", "/api/users/x"),
    ("post", "/api/search"), ("get", "/api/search"), ("put", "/api/search/phones"), ("delete", "/api/search"),
    ("get", "/api/searches"), ("delete", "/api/searches/1"), ("get", "/api/phones"),
    ("get", "/api/phones/alice/locations"), ("delete", "/api/phones/alice/locations"),
    ("get", "/api/settings"), ("put", "/api/settings"), ("get", "/api/link"), ("get", "/api/link/qr.svg"),
    ("get", "/api/searches/1/alerts"), ("get", "/api/searches/1/photos/0"), ("get", "/api/alerts/1/image")])
def test_phone_users_are_refused(phone_client, method, url):
    assert getattr(phone_client, method)(url).status_code == 403


def test_logged_out_is_401(tmp_path, store, rec, engine, recording_broker):
    c = TestClient(create_app(load_or_create(tmp_path), store, rec, engine, recording_broker),
                   base_url="https://testserver")
    assert c.get("/api/users").status_code == 401


def test_list_users(admin_client):
    assert admin_client.get("/api/users").json() == [
        {"username": "alice", "role": "phone"}, {"username": "bob", "role": "phone"},
        {"username": "boss", "role": "admin"}]


def test_add_user_also_creates_broker_login(admin_client, store, recording_broker):
    r = admin_client.post("/api/users", json={"username": "phone2", "password": "secret3", "role": "phone"})
    assert r.status_code == 201
    assert recording_broker.calls[-1] == ("put_user", "phone2", store.get("phone2").broker_password, "phone")


def test_add_user_error(admin_client):
    r = admin_client.post("/api/users", json={"username": "Bad Name", "password": "secret3", "role": "phone"})
    assert r.status_code == 400
    assert r.json() == {"error": "Username: lowercase letters, digits, _ and - only, up to 32."}


def test_remove_user(admin_client, recording_broker):
    assert admin_client.delete("/api/users/alice").status_code == 204
    assert recording_broker.calls[-1] == ("delete_user", "alice")
    assert admin_client.delete("/api/users/alice").status_code == 404


def test_cannot_remove_self(admin_client):
    r = admin_client.delete("/api/users/boss")
    assert r.status_code == 400 and r.json() == {"error": "You can't remove yourself."}


def test_removed_phone_leaves_running_search(admin_client):
    start(admin_client, phones='["alice", "bob"]')
    admin_client.delete("/api/users/alice")
    assert admin_client.get("/api/search").json()["phones"] == ["bob"]


def test_removing_the_last_chosen_phone_stops_the_search(admin_client, engine):
    start(admin_client, phones='["alice"]')
    admin_client.delete("/api/users/alice")
    assert engine.active is None  # must not widen to all phones


def test_start_search_for_selected_phones(admin_client):
    r = start(admin_client, phones='["alice"]')
    assert r.status_code == 200 and r.json() == {"id": 1, "name": "Shivi", "note": None}
    s = admin_client.get("/api/search").json()
    assert s["phones"] == ["alice"] and len(s["faces"]) == 2
    face = admin_client.get(s["faces"][0])
    assert face.status_code == 200 and face.headers["content-type"] == "image/jpeg"


def test_start_search_for_all(admin_client):
    start(admin_client)
    assert admin_client.get("/api/search").json()["phones"] is None


def test_start_search_errors(admin_client):
    assert start(admin_client, name=" ").json() == {"error": "Type the person's name."}
    assert start(admin_client, phones="[]").json() == {"error": "Pick at least one phone."}
    assert start(admin_client, phones='["zed"]').json() == {"error": "Unknown phone: zed"}
    assert start(admin_client, phones="nonsense").status_code == 400
    assert start(admin_client, photos=6).json() == {"error": "Pick at most 5 photos."}


def test_photo_too_big(admin_client):
    r = admin_client.post("/api/search", data={"name": "S", "phones": "all"},
                          files=[("photos", ("big.jpg", b"x" * (10 * 1024 * 1024 + 1), "image/jpeg"))])
    assert r.status_code == 400 and r.json() == {"error": "Each photo must be under 10 MB."}


def test_change_phones_and_stop(admin_client):
    start(admin_client)
    assert admin_client.put("/api/search/phones", json={"phones": ["bob"]}).status_code == 200
    assert admin_client.get("/api/search").json()["phones"] == ["bob"]
    assert admin_client.delete("/api/search").status_code == 204
    assert admin_client.get("/api/search").json() is None
    r = admin_client.put("/api/search/phones", json={"phones": ["bob"]})
    assert r.status_code == 400 and r.json() == {"error": "No search is running."}


def test_history(admin_client):
    start(admin_client, "First")
    start(admin_client, "Second", photos=1)
    h = admin_client.get("/api/searches").json()
    assert [(s["name"], s["photoCount"]) for s in h] == [("Second", 1), ("First", 2)]
    assert admin_client.get("/api/searches/1/photos/0?kind=photo").headers["content-type"] == "image/jpeg"
    assert admin_client.get("/api/searches/1/photos/9").status_code == 404
    assert admin_client.get("/api/searches/1/photos/0?kind=bad").status_code == 404
    assert admin_client.delete("/api/searches/1").status_code == 204
    assert [s["name"] for s in admin_client.get("/api/searches").json()] == ["Second"]
    assert admin_client.delete("/api/searches/1").status_code == 404


def test_deleting_the_running_search_stops_it(admin_client, engine):
    start(admin_client)
    assert admin_client.delete("/api/searches/1").status_code == 204
    assert engine.active is None and admin_client.get("/api/search").json() is None


def test_alert_image(admin_client, engine, stub, rec):
    sid = start(admin_client).json()["id"]
    for seq in (1, 2, 3):
        stub.hits.append(hit(0.71))
        frame(engine, "alice", sid, seq)
        engine.process_pending()
    alerts = admin_client.get(f"/api/searches/{sid}/alerts").json()
    assert len(alerts) == 1
    a = alerts[0]
    assert a["user"] == "alice" and a["searchId"] == sid and a["name"] == "Shivi" and a["loc"] == LOC
    assert a["image"] == f"/api/alerts/{a['id']}/image" and "snapshot" not in a
    img = admin_client.get(a["image"])
    assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg"
    assert admin_client.get("/api/alerts/99/image").status_code == 404
    assert admin_client.get("/api/searches/99/alerts").status_code == 404


def test_locations(admin_client, rec):
    rec.log_location("alice", "d1", 1, Location(1.0, 2.0, 3.0))
    rec.log_location("alice", "d1", 2, Location(4.0, 5.0, None))
    got = admin_client.get("/api/phones/alice/locations").json()
    assert [g["t"] for g in got] == [2, 1]
    assert admin_client.delete("/api/phones/alice/locations").status_code == 204
    assert admin_client.get("/api/phones/alice/locations").json() == []


def test_phones(admin_client):
    assert [p["user"] for p in admin_client.get("/api/phones").json()] == ["alice", "bob"]


def test_settings_roundtrip(admin_client, engine):
    assert admin_client.get("/api/settings").json() == {"frameMs": 500, "hbMs": 60000, "jpegQuality": 0.7, "threshold": 0.5}
    r = admin_client.put("/api/settings", json={"frameMs": 1000})
    assert r.status_code == 200 and r.json() == {"frameMs": 1000, "hbMs": 60000, "jpegQuality": 0.7, "threshold": 0.5}
    assert engine.settings.frame_ms == 1000


def test_settings_invalid_unchanged(admin_client):
    r = admin_client.put("/api/settings", json={"threshold": 2})
    assert r.status_code == 400 and r.json() == {"error": "Threshold: 0.30–0.90."}
    assert admin_client.get("/api/settings").json()["threshold"] == 0.5


def test_link_and_qr(admin_client_with_url):
    assert admin_client_with_url.get("/api/link").json() == {"url": "https://x.trycloudflare.com"}
    qr = admin_client_with_url.get("/api/link/qr.svg")
    assert qr.headers["content-type"].startswith("image/svg+xml") and qr.content.startswith(b"<")


def test_no_link_no_qr(admin_client):
    assert admin_client.get("/api/link").json() == {"url": None}
    assert admin_client.get("/api/link/qr.svg").status_code == 404
