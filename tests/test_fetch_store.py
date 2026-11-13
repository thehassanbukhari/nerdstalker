import sqlite3
import threading

import pytest

from nerdstalker import cache, report
from nerdstalker.exceptions import GitHubAPIError, OperationCancelled

USER = {
    "username": "alice",
    "name": "Alice",
    "avatar_url": "",
    "joined_at": "2020-01-01T00:00:00Z",
    "public_repos": 2,
    "followers": 1,
}
REPOS = [
    {"id": 1, "name": "a", "stars": 3},
    {"id": 2, "name": "b", "stars": 0},
]


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "DB_PATH", str(tmp_path / "test.sqlite"))
    cache.init_db()


def _patch_fetch(monkeypatch, fail_on=None):
    monkeypatch.setattr(report.fetch, "get_user", lambda u: dict(USER))
    monkeypatch.setattr(report.fetch, "get_repos", lambda u: list(REPOS))

    def languages(user, repo_name):
        if repo_name == fail_on:
            raise GitHubAPIError("boom")
        return {"Python": 100}

    monkeypatch.setattr(report.fetch, "get_languages", languages)
    monkeypatch.setattr(report.fetch, "get_commit_dates", lambda u, r: ["2026-01-01T00:00:00Z"])


def _row_count(table):
    conn = sqlite3.connect(cache.DB_PATH)
    n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    conn.close()
    return n


def _fetched_at():
    conn = sqlite3.connect(cache.DB_PATH)
    row = conn.execute("SELECT fetched_at FROM Users WHERE username = 'alice'").fetchone()
    conn.close()
    return row[0] if row else None


def test_successful_fetch_stores_everything(db, monkeypatch):
    _patch_fetch(monkeypatch)
    report.fetch_and_store("alice")
    assert len(cache.get_cached_repos("alice")) == 2
    assert _row_count("Languages") == 2
    assert _row_count("Commits") == 2


def test_failed_refresh_keeps_old_data(db, monkeypatch):
    _patch_fetch(monkeypatch)
    report.fetch_and_store("alice")
    before = _fetched_at()

    _patch_fetch(monkeypatch, fail_on="b")
    with pytest.raises(GitHubAPIError):
        report.fetch_and_store("alice")

    assert _fetched_at() == before
    assert len(cache.get_cached_repos("alice")) == 2
    assert _row_count("Languages") == 2


def test_cancel_on_first_fetch_writes_nothing(db, monkeypatch):
    _patch_fetch(monkeypatch)
    event = threading.Event()
    event.set()
    with pytest.raises(OperationCancelled):
        report.fetch_and_store("alice", cancel_event=event)
    assert _row_count("Users") == 0
    assert _row_count("Repos") == 0
