import os
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  username TEXT PRIMARY KEY,
  role TEXT NOT NULL CHECK(role IN ('admin','phone')),
  password_hash TEXT NOT NULL, broker_password TEXT NOT NULL, created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS searches(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, started_by TEXT NOT NULL,
  started_at INTEGER NOT NULL, stopped_at INTEGER, all_phones INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS search_phones(
  search_id INTEGER NOT NULL REFERENCES searches(id) ON DELETE CASCADE, username TEXT NOT NULL,
  PRIMARY KEY(search_id, username));
CREATE TABLE IF NOT EXISTS search_photos(
  search_id INTEGER NOT NULL REFERENCES searches(id) ON DELETE CASCADE, position INTEGER NOT NULL,
  photo BLOB NOT NULL, face BLOB NOT NULL, embedding BLOB NOT NULL, face_count INTEGER NOT NULL,
  PRIMARY KEY(search_id, position));
CREATE TABLE IF NOT EXISTS alerts(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  search_id INTEGER NOT NULL REFERENCES searches(id) ON DELETE CASCADE,
  username TEXT NOT NULL, device TEXT NOT NULL, score REAL NOT NULL, frame_seq INTEGER NOT NULL,
  t INTEGER NOT NULL, lat REAL NOT NULL, lon REAL NOT NULL, acc REAL, snapshot BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS locations(
  id INTEGER PRIMARY KEY, username TEXT NOT NULL, device TEXT NOT NULL, t INTEGER NOT NULL,
  lat REAL NOT NULL, lon REAL NOT NULL, acc REAL);
CREATE INDEX IF NOT EXISTS alerts_search ON alerts(search_id);
CREATE INDEX IF NOT EXISTS locations_user_t ON locations(username, t);
"""


class Database:
    def __init__(self, path: Path):
        # Create the file 0600 first: SQLite gives -wal/-shm the main file's mode.
        os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o600))
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.execute("PRAGMA journal_mode=WAL")
        with self.transaction() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        """Every read and write goes through here: one lock, commit or roll back."""
        with self._lock:
            with self.conn:
                yield self.conn
