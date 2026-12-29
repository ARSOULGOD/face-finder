import pytest
from fastapi.testclient import TestClient

from facefinder_web.app import create_app
from facefinder_web.config import load_or_create
from facefinder_web.db import Database
from facefinder_web.engine import Engine
from facefinder_web.records import Records
from facefinder_web.users import UserStore


@pytest.fixture
def store(tmp_path):
    s = UserStore(Database(tmp_path / "t.db"))
    s.add("boss", "bosspass", "admin")
    s.add("alice", "alicepass", "phone")
    return s


@pytest.fixture
def client(tmp_path, store, recording_broker):
    db = store.db
    records = Records(db)
    engine = Engine(None, lambda t, p: None, records, store.phone_users)
    app = create_app(load_or_create(tmp_path), store, records, engine, recording_broker)
    return TestClient(app, base_url="https://testserver")


def login(client, user, password):
    return client.post("/login", data={"username": user, "password": password}, follow_redirects=False)


def test_root_logged_out_goes_to_login(client):
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"


def test_pages_logged_out_redirect_api_401(client):
    assert client.get("/admin", follow_redirects=False).headers["location"] == "/login"
    assert client.get("/phone", follow_redirects=False).status_code == 303
    assert client.get("/api/me").status_code == 401


def test_login_page_served(client):
    assert "Wrong username or password." in client.get("/login").text


def test_wrong_login(client):
    r = login(client, "boss", "nope")
    assert r.status_code == 303 and r.headers["location"] == "/login?error=1"


def test_unencodable_password_is_wrong_password(client, store, monkeypatch):
    # A form body cannot carry a lone surrogate, so make scrypt's encode fail the way it would.
    def boom(*a):
        raise UnicodeEncodeError("utf-8", "x", 0, 1, "surrogates not allowed")
    monkeypatch.setattr(store, "check", boom)
    r = login(client, "boss", "bosspass")
    assert r.status_code == 303 and r.headers["location"] == "/login?error=1"


def test_admin_lands_on_admin(client):
    assert login(client, "boss", "bosspass").headers["location"] == "/"
    assert client.get("/", follow_redirects=False).headers["location"] == "/admin"
    assert client.get("/admin").status_code == 200


def test_phone_lands_on_phone(client):
    login(client, "alice", "alicepass")
    assert client.get("/", follow_redirects=False).headers["location"] == "/phone"
    assert client.get("/phone").status_code == 200


def test_roles_enforced(client):
    login(client, "alice", "alicepass")
    assert client.get("/admin").status_code == 403
    client.post("/logout")
    login(client, "boss", "bosspass")
    assert client.get("/phone").status_code == 403


def test_me_gives_only_own_broker_password(client, store):
    login(client, "alice", "alicepass")
    assert client.get("/api/me").json() == {"username": "alice", "role": "phone",
                                            "brokerPassword": store.get("alice").broker_password}


def test_logout(client):
    login(client, "alice", "alicepass")
    r = client.post("/logout", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"
    assert client.get("/api/me").status_code == 401


def test_session_cookie_flags(client):
    cookie = login(client, "alice", "alicepass").headers["set-cookie"].lower()
    assert "secure" in cookie and "httponly" in cookie and "samesite=strict" in cookie


def test_removed_user_session_is_dead(client, store):
    login(client, "alice", "alicepass")
    store.remove("alice")
    assert client.get("/api/me").status_code == 401


def test_login_blocked_looks_like_wrong_password(client):
    for _ in range(5):
        login(client, "boss", "nope")
    r = login(client, "boss", "bosspass")
    assert r.status_code == 303 and r.headers["location"] == "/login?error=1"


def test_unknown_usernames_leave_no_throttle_entries(tmp_path, store, recording_broker):
    from facefinder_web.users import LoginThrottle
    throttle = LoginThrottle()
    records = Records(store.db)
    engine = Engine(None, lambda t, p: None, records, store.phone_users)
    c = TestClient(create_app(load_or_create(tmp_path), store, records, engine, recording_broker,
                              throttle=throttle), base_url="https://testserver")
    for i in range(20):
        r = login(c, f"nobody{i}", "whatever")
        assert r.headers["location"] == "/login?error=1"
    assert throttle._fails == {}
    login(c, "boss", "nope")
    assert list(throttle._fails) == ["boss"]


def test_oversized_body_rejected_before_login_check(client):
    r = client.put("/api/settings", content=b"x" * (60 * 1024 * 1024),
                   headers={"content-type": "application/json"})
    assert r.status_code == 413
