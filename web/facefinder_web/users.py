import base64
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
from dataclasses import dataclass

from .db import Database

RESERVED = {"ff-server", "default"}
NAME_RE = re.compile(r"^[a-z0-9_-]{1,32}$")


def now_ms() -> int:
    return time.time_ns() // 1_000_000


def _hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    return "scrypt$%s$%s" % (base64.b64encode(salt).decode(), base64.b64encode(_hash(password, salt)).decode())


def verify_password(password: str, stored: str) -> bool:
    _, salt, digest = stored.split("$")
    return hmac.compare_digest(_hash(password, base64.b64decode(salt)), base64.b64decode(digest))


_DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


@dataclass(frozen=True)
class User:
    username: str
    role: str
    password_hash: str
    broker_password: str


class UserStore:
    def __init__(self, db: Database):
        self.db = db

    def add(self, username: str, password: str, role: str) -> User:
        if not NAME_RE.fullmatch(username):
            raise ValueError("Username: lowercase letters, digits, _ and - only, up to 32.")
        if username in RESERVED:
            raise ValueError("That username is taken.")
        if len(password) < 6:
            raise ValueError("Password: at least 6 characters.")
        if role not in ("admin", "phone"):
            raise ValueError("Role must be admin or phone.")
        user = User(username, role, hash_password(password), secrets.token_urlsafe(32))
        try:
            with self.db.transaction() as c:
                c.execute("INSERT INTO users VALUES(?,?,?,?,?)",
                          (user.username, role, user.password_hash, user.broker_password, now_ms()))
        except sqlite3.IntegrityError:
            raise ValueError("That username is taken.") from None
        return user

    def remove(self, username: str) -> bool:
        with self.db.transaction() as c:
            return c.execute("DELETE FROM users WHERE username=?", (username,)).rowcount > 0

    def get(self, username: str) -> User | None:
        with self.db.transaction() as c:
            row = c.execute("SELECT username, role, password_hash, broker_password FROM users "
                            "WHERE username=?", (username,)).fetchone()
        return User(*row) if row else None

    def check(self, username: str, password: str) -> User | None:
        user = self.get(username)
        # Unknown user: still do the scrypt work so timing doesn't reveal which names exist.
        if not verify_password(password, user.password_hash if user else _DUMMY_HASH):
            return None
        return user

    def all(self) -> list[User]:
        with self.db.transaction() as c:
            rows = c.execute("SELECT username, role, password_hash, broker_password FROM users "
                             "ORDER BY username").fetchall()
        return [User(*r) for r in rows]

    def phone_users(self) -> list[str]:
        with self.db.transaction() as c:
            return [r[0] for r in c.execute("SELECT username FROM users WHERE role='phone' ORDER BY username")]


class LoginThrottle:
    def __init__(self, max_failures: int = 5, window_ms: int = 300_000, clock=now_ms):
        self.max, self.window, self.clock = max_failures, window_ms, clock
        self._fails: dict[str, list[int]] = {}

    def _recent(self, username: str) -> list[int]:
        cutoff = self.clock() - self.window
        recent = [t for t in self._fails.get(username, []) if t >= cutoff]
        if recent:
            self._fails[username] = recent
        else:
            self._fails.pop(username, None)
        return recent

    def blocked(self, username: str) -> bool:
        return len(self._recent(username)) >= self.max

    def failed(self, username: str) -> None:
        self._recent(username)
        self._fails.setdefault(username, []).append(self.clock())

    def succeeded(self, username: str) -> None:
        self._fails.pop(username, None)
