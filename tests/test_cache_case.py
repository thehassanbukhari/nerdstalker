import sqlite3

import pytest

from nerdstalker import cache


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "DB_PATH", str(tmp_path / "test.sqlite"))
    cache.init_db()


def test_watchlist_add_is_case_insensitive(db):
    cache.add_to_watchlist("Alice", 24)
    cache.add_to_watchlist("alice", 12)
    entries = cache.get_watchlist()
    assert len(entries) == 1
    assert entries[0]["interval_hours"] == 12


def test_watchlist_mark_checked_and_remove_ignore_case(db):
    cache.add_to_watchlist("Alice", 24)
    cache.mark_watchlist_checked("ALICE")
    assert cache.get_watchlist()[0]["last_checked_at"] is not None
    cache.remove_from_watchlist("aLiCe")
    assert cache.get_watchlist() == []


def test_mark_profile_viewed_ignores_case(db):
    cache.upsert_user("Alice", "A", "", "2020-01-01T00:00:00Z", 0)
    cache.mark_profile_viewed("alice")
    conn = sqlite3.connect(cache.DB_PATH)
    viewed = conn.execute("SELECT last_viewed_at FROM Users").fetchone()[0]
    conn.close()
    assert viewed is not None
