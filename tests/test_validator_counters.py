"""Used-counter store: strictly increasing per tag, atomic, survives restarts."""

import threading

import pytest

from tto_validator.counters import CounterStore, CounterStoreError

UID, UID2 = "043F13E2151990", "04AABBCCDDEEFF"


def test_a_counter_is_accepted_once_and_only_a_higher_one_after(tmp_path):
    s = CounterStore(tmp_path / "c.db")
    assert s.consume(UID, 5) is True
    assert s.consume(UID, 5) is False
    assert s.consume(UID, 4) is False
    assert s.consume(UID, 6) is True


def test_counter_zero_is_valid_for_a_new_tag(tmp_path):
    s = CounterStore(tmp_path / "c.db")
    assert s.consume(UID, 0) is True
    assert s.consume(UID, 0) is False


def test_tags_are_independent(tmp_path):
    s = CounterStore(tmp_path / "c.db")
    assert s.consume(UID, 9) is True
    assert s.consume(UID2, 1) is True


def test_state_survives_a_restart(tmp_path):
    CounterStore(tmp_path / "c.db").consume(UID, 7)
    assert CounterStore(tmp_path / "c.db").consume(UID, 7) is False


def test_parallel_taps_of_one_counter_win_exactly_once(tmp_path):
    s = CounterStore(tmp_path / "c.db")
    barrier = threading.Barrier(8)
    wins = []

    def go():
        barrier.wait()
        wins.append(CounterStore(tmp_path / "c.db").consume(UID, 3))

    threads = [threading.Thread(target=go) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert wins.count(True) == 1
    assert s.consume(UID, 3) is False


def test_an_unusable_database_is_a_store_error_not_a_yes_or_no(tmp_path):
    s = CounterStore(tmp_path / "missing-dir" / "c.db")
    with pytest.raises(CounterStoreError):
        s.consume(UID, 1)


def test_healthy_reports_whether_the_database_is_usable(tmp_path):
    assert CounterStore(tmp_path / "c.db").healthy() is True
    assert CounterStore(tmp_path / "missing-dir" / "c.db").healthy() is False
