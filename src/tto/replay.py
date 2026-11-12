"""Tap replay guard (gsworks ADR-0006): strictly increasing counter, plus a grace window
in which the same counter is accepted again (page reloads, NFC double-opens)."""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path


class ReplayGuard:
    def __init__(
        self,
        db_path: str | Path,
        grace_seconds: int = 600,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.db_path = str(db_path)
        self.grace_seconds = grace_seconds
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
        """Return True and record the tap if it is fresh; False if replayed."""
        now = datetime.fromtimestamp(self.clock(), tz=UTC)
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")  # serialise across gunicorn workers
            row = conn.execute("SELECT max_ctr, first_seen FROM taps WHERE uid = ?", (uid,)).fetchone()
            if row is None or counter > row[0]:
                conn.execute(
                    "INSERT INTO taps (uid, max_ctr, first_seen) VALUES (?, ?, ?)"
                    " ON CONFLICT(uid) DO UPDATE SET max_ctr = excluded.max_ctr, first_seen = excluded.first_seen",
                    (uid, counter, now.isoformat()),
                )
                conn.execute("COMMIT")
                return True
            conn.execute("ROLLBACK")
            first_seen = datetime.fromisoformat(row[1])
            return counter == row[0] and now - first_seen <= timedelta(seconds=self.grace_seconds)
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()
