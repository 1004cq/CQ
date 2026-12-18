"""Private CQ managed-proxy credential broker.

No public listener, proxy traffic handler or production authentication adapter.
The caller must authenticate installations and enforce admission before issuing.
"""
from __future__ import annotations

import hashlib
from contextlib import closing
import hmac
import re
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Callable

NODES = {"q1": "q1.cq.je", "q2": "q2.cq.je", "q3": "q3.cq.je"}
PORT = 999
LEASE_SECONDS = 900
REFRESH_BEFORE_SECONDS = 120
MIN_ISSUE_INTERVAL_SECONDS = 60
MAX_ACTIVE_CREDENTIALS = 30000
DEVICE_RE = re.compile(r"[A-Za-z0-9_-]{16,128}\Z")
USERNAME_RE = re.compile(r"cqje-(q[123])-[A-Za-z0-9_-]{16,40}\Z")
PASSWORD_RE = re.compile(r"[A-Za-z0-9_-]{32}\Z")


class RateLimited(Exception):
    pass


class CapacityExceeded(Exception):
    pass


class LeaseStore:
    """Issue only after a trusted gateway has authenticated an installation.

    Temporary credentials are separate for each node. Hashes, not passwords,
    are kept in the database. Existing sessions must be expired by the
    node-side adapter; this store authorizes new handshakes only.
    """

    def __init__(self, path: str | Path, pepper: bytes, *,
                 clock: Callable[[], float] = time.time,
                 max_active: int = MAX_ACTIVE_CREDENTIALS):
        if len(pepper) < 32:
            raise ValueError("credential hash key must be at least 32 bytes")
        if max_active < len(NODES):
            raise ValueError("invalid credential capacity")
        self.path = str(path)
        self.pepper = pepper
        self.clock = clock
        self.max_active = max_active
        with closing(self._connect()) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS credentials (
                    username TEXT PRIMARY KEY,
                    node TEXT NOT NULL,
                    device BLOB NOT NULL,
                    digest BLOB NOT NULL,
                    expires INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS credentials_expires ON credentials(expires);
                CREATE INDEX IF NOT EXISTS credentials_device ON credentials(device);
                CREATE TABLE IF NOT EXISTS issuance (
                    device BLOB PRIMARY KEY,
                    last_issued INTEGER NOT NULL
                );
            """)

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        db.execute("PRAGMA busy_timeout=5000")
        db.execute("PRAGMA journal_mode=WAL")
        return db

    def _digest(self, purpose: str, *parts: str) -> bytes:
        return hmac.digest(self.pepper, "\x00".join((purpose, *parts)).encode("utf-8"), hashlib.sha256)

    def _device(self, device: str) -> bytes:
        if not isinstance(device, str) or not DEVICE_RE.fullmatch(device):
            raise ValueError("invalid installation identifier")
        return self._digest("installation-v1", device)

    def issue(self, device: str) -> dict:
        device_key = self._device(device)
        now = int(self.clock())
        expires = now + LEASE_SECONDS
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM credentials WHERE expires <= ?", (now,))
            db.execute("DELETE FROM issuance WHERE last_issued <= ?", (now - 86400,))
            row = db.execute("SELECT last_issued FROM issuance WHERE device = ?", (device_key,)).fetchone()
            if row and now - row[0] < MIN_ISSUE_INTERVAL_SECONDS:
                raise RateLimited()
            # Retain previously issued credentials briefly so clients can switch
            # after refresh without breaking a handshake in progress.
            db.execute("UPDATE credentials SET expires = MIN(expires, ?) WHERE device = ?",
                       (now + REFRESH_BEFORE_SECONDS, device_key))
            count = db.execute("SELECT COUNT(*) FROM credentials").fetchone()[0]
            if count + len(NODES) > self.max_active:
                raise CapacityExceeded()
            nodes = []
            for node, host in NODES.items():
                username = f"cqje-{node}-{secrets.token_urlsafe(15)}"
                password = secrets.token_urlsafe(24)
                digest = self._digest("socks5-v1", node, username, password)
                db.execute("INSERT INTO credentials VALUES (?, ?, ?, ?, ?)",
                           (username, node, device_key, digest, expires))
                nodes.append({"id": node, "host": host, "port": PORT,
                              "protocol": "socks5", "username": username,
                              "password": password})
            db.execute("INSERT INTO issuance VALUES (?, ?) ON CONFLICT(device) DO UPDATE SET last_issued = excluded.last_issued",
                       (device_key, now))
            db.commit()
            return {"version": 1, "expiresAt": expires,
                    "refreshAfter": expires - REFRESH_BEFORE_SECONDS, "nodes": nodes}
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def verify(self, node: str, username: str, password: str) -> dict:
        denied = {"allowed": False}
        if (not isinstance(node, str) or node not in NODES or not isinstance(username, str)
                or not isinstance(password, str)
                or not USERNAME_RE.fullmatch(username)
                or not PASSWORD_RE.fullmatch(password)):
            return denied
        if not username.startswith(f"cqje-{node}-"):
            return denied
        now = int(self.clock())
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT digest, expires FROM credentials WHERE username = ? AND node = ?",
                (username, node),
            ).fetchone()
        candidate = self._digest("socks5-v1", node, username, password)
        known = row[0] if row else b"\x00" * 32
        good = hmac.compare_digest(known, candidate)
        if not row or not good or row[1] <= now:
            return denied
        return {"allowed": True, "expiresAt": row[1]}

    def revoke(self, device: str) -> int:
        key = self._device(device)
        with closing(self._connect()) as db:
            return db.execute("DELETE FROM credentials WHERE device = ?", (key,)).rowcount

    def purge_expired(self) -> int:
        now = int(self.clock())
        with closing(self._connect()) as db:
            count = db.execute("DELETE FROM credentials WHERE expires <= ?", (now,)).rowcount
            db.execute("DELETE FROM issuance WHERE last_issued <= ?", (now - 86400,))
            return count
