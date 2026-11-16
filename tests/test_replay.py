"""Replay guard: a counter is accepted once; only a strictly higher counter is accepted afterwards."""

import sqlite3
import tempfile
import threading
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
        self.guard = ReplayGuard(Path(self.tmp.name) / "replay.db", clock=self.clock)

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

    def test_same_counter_is_rejected_immediately(self) -> None:
        self.guard.accept("04AABBCCDDEEFF", 5)
        self.assertFalse(self.guard.accept("04AABBCCDDEEFF", 5))

    def test_same_counter_is_rejected_however_long_we_wait(self) -> None:
        self.guard.accept("04AABBCCDDEEFF", 5)
        self.clock.now += 10 * 86400
        self.assertFalse(self.guard.accept("04AABBCCDDEEFF", 5))

    def test_a_rejected_attempt_does_not_change_the_stored_counter(self) -> None:
        self.guard.accept("04AABBCCDDEEFF", 9)
        self.guard.accept("04AABBCCDDEEFF", 3)
        self.assertFalse(self.guard.accept("04AABBCCDDEEFF", 9))
        self.assertTrue(self.guard.accept("04AABBCCDDEEFF", 10))

    def test_uids_independent(self) -> None:
        self.guard.accept("04AABBCCDDEEFF", 9)
        self.assertTrue(self.guard.accept("04112233445566", 1))

    def test_state_persists_across_instances(self) -> None:
        self.guard.accept("04AABBCCDDEEFF", 5)
        again = ReplayGuard(Path(self.tmp.name) / "replay.db", clock=self.clock)
        self.assertFalse(again.accept("04AABBCCDDEEFF", 5))
        self.assertFalse(again.accept("04AABBCCDDEEFF", 4))

    def test_first_seen_stored_as_iso8601_utc(self) -> None:
        self.guard.accept("04AABBCCDDEEFF", 5)
        (value,) = (
            sqlite3.connect(Path(self.tmp.name) / "replay.db")
            .execute("SELECT first_seen FROM taps")
            .fetchone()
        )
        self.assertEqual(value, "1970-01-12T13:46:40+00:00")

    def test_same_counter_at_the_same_moment_is_accepted_exactly_once(self) -> None:
        results: list[bool] = []
        barrier = threading.Barrier(8)

        def tap() -> None:
            barrier.wait()
            results.append(self.guard.accept("04AABBCCDDEEFF", 42))

        threads = [threading.Thread(target=tap) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(sorted(results), [False] * 7 + [True])

    def test_two_guards_on_one_file_race_safely(self) -> None:
        other = ReplayGuard(Path(self.tmp.name) / "replay.db", clock=self.clock)
        results: list[bool] = []
        barrier = threading.Barrier(2)

        def tap(guard: ReplayGuard) -> None:
            barrier.wait()
            results.append(guard.accept("04AABBCCDDEEFF", 7))

        threads = [threading.Thread(target=tap, args=(g,)) for g in (self.guard, other)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(sorted(results), [False, True])

    def test_unwritable_location_fails_on_use_not_construction(self) -> None:
        guard = ReplayGuard("/nonexistent-dir/replay.db")
        with self.assertRaises(sqlite3.OperationalError):
            guard.accept("04AABBCCDDEEFF", 1)
