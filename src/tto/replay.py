"""Tap replay guard: a counter is single use. Only a strictly higher counter than any seen for
that tag is accepted (Sprint 2 removed the same-counter grace window inherited from gsworks
ADR-0006; ADR-0005)."""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path


class ReplayGuard:
    def __init__(self, db_path: str | Path, clock: Callable[[], float] = time.time) -> None:
        self.db_path = str(db_path)
        self.clock = clock
        self._ready = False  # table created lazily so startup never touches disk

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=5, isolation_level=None)
        if not self._ready:
            try:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS taps ("
                    " uid TEXT PRIMARY KEY, max_ctr INTEGER NOT NULL,"
                    " first_seen TEXT NOT NULL)"  # ISO-8601 UTC, e.g. 2026-10-20T21:30:05.123456+00:00
                )
            except BaseException:
                conn.close()
                raise
            self._ready = True
        return conn

    def accept(self, uid: str, counter: int) -> bool:
        """Return True and record the tap if the counter is higher than any seen; False otherwise."""
        now = datetime.fromtimestamp(self.clock(), tz=UTC)
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")  # serialise across threads, workers and processes
            row = conn.execute("SELECT max_ctr FROM taps WHERE uid = ?", (uid,)).fetchone()
            if row is None or counter > row[0]:
                conn.execute(
                    "INSERT INTO taps (uid, max_ctr, first_seen) VALUES (?, ?, ?)"
                    " ON CONFLICT(uid) DO UPDATE SET max_ctr = excluded.max_ctr, first_seen = excluded.first_seen",
                    (uid, counter, now.isoformat()),
                )
                conn.execute("COMMIT")
                return True
            conn.execute("ROLLBACK")
            return False
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()
