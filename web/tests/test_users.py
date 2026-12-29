import pytest

from facefinder_web.db import Database
from facefinder_web.users import LoginThrottle, UserStore

USERNAME = "Username: lowercase letters, digits, _ and - only, up to 32."


@pytest.fixture
def path(tmp_path):
    return tmp_path / "t.db"


@pytest.fixture
def store(path):
    return UserStore(Database(path))


class Clock:
    def __init__(self):
        self.t = 0

    def __call__(self):
        return self.t


@pytest.fixture
def clock():
    return Clock()


def test_add_and_check(store):
    u = store.add("boss", "secret1", "admin")
    assert u.username == "boss" and u.role == "admin"
    assert store.check("boss", "secret1") == u
    assert store.get("boss") == u


def test_wrong_password(store):
    store.add("boss", "secret1", "admin")
    assert store.check("boss", "nope123") is None
    assert store.check("ghost", "secret1") is None


def test_password_not_stored_plainly(store, path):
    store.add("alice", "secret2", "phone")
    for f in path.parent.iterdir():
        assert b"secret2" not in f.read_bytes(), f


def test_broker_passwords_random(store):
    a = store.add("alice", "secret2", "phone")
    b = store.add("bob", "secret2", "phone")
    assert a.broker_password != b.broker_password and len(a.broker_password) >= 32
    assert a.password_hash != b.password_hash


@pytest.mark.parametrize("name", ["Alice", "a/b", "", "x" * 33, "a b", "alice\n"])
def test_bad_username(store, name):
    with pytest.raises(ValueError, match=USERNAME):
        store.add(name, "secret2", "phone")


@pytest.mark.parametrize("name", ["ff-server", "default"])
def test_reserved(store, name):
    with pytest.raises(ValueError, match="That username is taken."):
        store.add(name, "secret2", "phone")


def test_duplicate(store):
    store.add("alice", "secret2", "phone")
    with pytest.raises(ValueError, match="That username is taken."):
        store.add("alice", "secret3", "phone")


def test_short_password(store):
    with pytest.raises(ValueError, match="Password: at least 6 characters."):
        store.add("alice", "12345", "phone")


def test_bad_role(store):
    with pytest.raises(ValueError, match="Role must be admin or phone."):
        store.add("alice", "secret2", "root")


def test_remove(store):
    store.add("alice", "secret2", "phone")
    assert store.remove("alice") is True
    assert store.remove("alice") is False
    assert store.get("alice") is None


def test_phone_users(store):
    store.add("boss", "secret1", "admin")
    store.add("bob", "secret2", "phone")
    store.add("alice", "secret2", "phone")
    assert store.phone_users() == ["alice", "bob"]
    assert [u.username for u in store.all()] == ["alice", "bob", "boss"]


def test_throttle_blocks_after_five(clock):
    th = LoginThrottle(clock=clock)
    for _ in range(5):
        th.failed("boss")
    assert th.blocked("boss") and not th.blocked("alice")


def test_throttle_releases_after_window(clock):
    th = LoginThrottle(clock=clock)
    for _ in range(5):
        th.failed("boss")
    clock.t = 300_000
    assert th.blocked("boss")
    clock.t = 300_001
    assert not th.blocked("boss")


def test_throttle_success_clears(clock):
    th = LoginThrottle(clock=clock)
    for _ in range(4):
        th.failed("boss")
    th.succeeded("boss")
    for _ in range(4):
        th.failed("boss")
    assert not th.blocked("boss")


def test_unknown_user_still_does_scrypt_work(store, monkeypatch):
    from facefinder_web import users
    calls = []
    real = users.verify_password
    monkeypatch.setattr(users, "verify_password", lambda p, h: calls.append(h) or real(p, h))
    assert store.check("ghost", "secret1") is None
    assert len(calls) == 1
