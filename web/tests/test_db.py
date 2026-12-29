import stat

import pytest

from facefinder_web.db import Database


@pytest.fixture
def db(tmp_path):
    return Database(tmp_path / "t.db")


def test_schema_is_created_once(tmp_path):
    p = tmp_path / "t.db"
    Database(p)
    Database(p)
    assert stat.S_IMODE(p.stat().st_mode) == 0o600


def test_side_files_are_private(tmp_path):
    p = tmp_path / "t.db"
    d = Database(p)
    with d.transaction() as c:
        c.execute("INSERT INTO locations(username,device,t,lat,lon) VALUES('a','d',1,0,0)")
    for f in tmp_path.iterdir():
        assert stat.S_IMODE(f.stat().st_mode) == 0o600, f


def test_foreign_keys_on(db):
    assert db.conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_wal(db):
    assert db.conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_transaction_rolls_back(db):
    with pytest.raises(RuntimeError):
        with db.transaction() as c:
            c.execute("INSERT INTO locations(username,device,t,lat,lon) VALUES('a','d',1,0,0)")
            raise RuntimeError
    with db.transaction() as c:
        assert c.execute("SELECT COUNT(*) FROM locations").fetchone()[0] == 0
