import time
from types import SimpleNamespace

import pytest

from nerdstalker import fetch
from nerdstalker.exceptions import RateLimitError


def limit_message(monkeypatch, status, headers, auth):
    response = SimpleNamespace(status_code=status, headers=headers)
    monkeypatch.setattr(fetch, "_headers", lambda: auth)
    monkeypatch.setattr(fetch.requests, "get", lambda *a, **k: response)
    with pytest.raises(RateLimitError) as error:
        fetch._get("https://api.github.com/users/x")
    return str(error.value)


def hourly_headers():
    return {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": str(int(time.time()) + 1200)}


def test_without_token_suggests_one(monkeypatch):
    message = limit_message(monkeypatch, 403, hourly_headers(), {})
    assert "in about 20 minutes" in message
    assert "add a GitHub token" in message


def test_with_token_does_not_suggest_one(monkeypatch):
    message = limit_message(monkeypatch, 403, hourly_headers(), {"Authorization": "Bearer t"})
    assert "in about 20 minutes" in message
    assert "token" not in message


def test_secondary_limit(monkeypatch):
    message = limit_message(monkeypatch, 429, {"Retry-After": "60"}, {})
    assert "slow down" in message
