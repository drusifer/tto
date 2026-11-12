"""Replay guard: strictly increasing counter with same-counter grace window."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from tto.replay import ReplayGuard


class FakeClock:
    def __init__(self) -> None:
        self.now = 1_000_000.0

    def __call__(self) -> float:
        return self.now


class TestReplayGuard(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.clock = FakeClock()
        self.guard = ReplayGuard(Path(self.tmp.name) / "replay.db", grace_seconds=600, clock=self.clock)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_first_tap_accepted(self) -> None:
        self.assertTrue(self.guard.accept("04AABBCCDDEEFF", 5))

    def test_higher_counter_accepted(self) -> None:
        self.guard.accept("04AABBCCDDEEFF", 5)
        self.assertTrue(self.guard.accept("04AABBCCDDEEFF", 6))

    def test_lower_counter_rejected(self) -> None:
        self.guard.accept("04AABBCCDDEEFF", 5)
        self.assertFalse(self.guard.accept("04AABBCCDDEEFF", 4))

    def test_same_counter_within_grace_accepted(self) -> None:
        self.guard.accept("04AABBCCDDEEFF", 5)
        self.clock.now += 600
        self.assertTrue(self.guard.accept("04AABBCCDDEEFF", 5))

    def test_same_counter_after_grace_rejected(self) -> None:
        self.guard.accept("04AABBCCDDEEFF", 5)
        self.clock.now += 601
        self.assertFalse(self.guard.accept("04AABBCCDDEEFF", 5))

    def test_grace_measured_from_first_acceptance(self) -> None:
        self.guard.accept("04AABBCCDDEEFF", 5)
        self.clock.now += 400
        self.guard.accept("04AABBCCDDEEFF", 5)  # reload does not extend the window
        self.clock.now += 300
        self.assertFalse(self.guard.accept("04AABBCCDDEEFF", 5))

    def test_uids_independent(self) -> None:
        self.guard.accept("04AABBCCDDEEFF", 9)
        self.assertTrue(self.guard.accept("04112233445566", 1))

    def test_state_persists_across_instances(self) -> None:
        self.guard.accept("04AABBCCDDEEFF", 5)
        again = ReplayGuard(Path(self.tmp.name) / "replay.db", grace_seconds=600, clock=self.clock)
        self.assertFalse(again.accept("04AABBCCDDEEFF", 4))

    def test_first_seen_stored_as_iso8601_utc(self) -> None:
        import sqlite3

        self.guard.accept("04AABBCCDDEEFF", 5)
        (value,) = (
            sqlite3.connect(Path(self.tmp.name) / "replay.db")
            .execute("SELECT first_seen FROM taps")
            .fetchone()
        )
        self.assertEqual(value, "1970-01-12T13:46:40+00:00")

    def test_unwritable_location_fails_on_use_not_construction(self) -> None:
        guard = ReplayGuard("/nonexistent-dir/replay.db")
        with self.assertRaises(sqlite3.OperationalError):
            guard.accept("04AABBCCDDEEFF", 1)


if __name__ == "__main__":
    unittest.main()
