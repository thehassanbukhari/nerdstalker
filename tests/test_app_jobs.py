import threading

from nerdstalker import app, cache


def _api():
    return app.Api(window=None, home_url="file:///unused")


def test_unexpected_error_in_report_thread_sets_error_state(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("kaboom")

    monkeypatch.setattr(app, "run_report", boom)
    api = _api()
    api._run_report_thread("alice", False, threading.Event())
    job = api._report_jobs["alice"]
    assert job["status"] == "error"
    assert job["error"] == app.SOMETHING_WRONG


def test_unexpected_error_in_check_thread_sets_error_state(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("kaboom")

    monkeypatch.setattr(cache, "is_stale", boom)
    api = _api()
    api._check_thread("alice")
    job = api._username_checks["alice"]
    assert job["status"] == "error"
    assert job["error"] == app.SOMETHING_WRONG
