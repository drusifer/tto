"""Used counters: per tag, strictly increasing, atomic across threads, workers and processes (SQLite)."""

from __future__ import annotations

import sqlite3
from pathlib import Path


class CounterStoreError(Exception):
    """The database could not be read or written. The caller must neither accept nor reject the tap."""


class CounterStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = str(db_path)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=5, isolation_level=None)
        try:
            conn.execute("CREATE TABLE IF NOT EXISTS counters (uid TEXT PRIMARY KEY, last INTEGER NOT NULL)")
        except BaseException:
            conn.close()
            raise
        return conn

    def consume(self, uid: str, counter: int) -> bool:
        """True and recorded if `counter` is higher than any consumed for `uid`; False for a replay."""
        try:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")  # serialises writers
                row = conn.execute("SELECT last FROM counters WHERE uid = ?", (uid,)).fetchone()
                if row is not None and counter <= row[0]:
                    conn.execute("ROLLBACK")
                    return False
                conn.execute(
                    "INSERT INTO counters (uid, last) VALUES (?, ?)"
                    " ON CONFLICT(uid) DO UPDATE SET last = excluded.last",
                    (uid, counter),
                )
                conn.execute("COMMIT")
                return True
            except BaseException:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
            finally:
                conn.close()
        except sqlite3.Error as exc:
            raise CounterStoreError(exc.__class__.__name__) from exc

    def healthy(self) -> bool:
        try:
            self._connect().close()
            return True
        except sqlite3.Error:
            return False
