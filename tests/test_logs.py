import logging
import sys
import threading

import pytest

from nerdstalker import logs


@pytest.fixture
def clean_logger(tmp_path, monkeypatch):
    monkeypatch.setattr(logs, "LOG_PATH", tmp_path / "test.log")
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    logger = logging.getLogger("nerdstalker")
    for h in list(logger.handlers):
        logger.removeHandler(h)
        h.close()
    yield logger
    for h in list(logger.handlers):
        logger.removeHandler(h)
        h.close()


def _flush(logger):
    for h in logger.handlers:
        h.flush()


def test_messages_reach_the_log_file(clean_logger, tmp_path):
    logs.setup_logging()
    clean_logger.error("hello from the test")
    _flush(clean_logger)
    assert "hello from the test" in (tmp_path / "test.log").read_text(encoding="utf-8")


def test_uncaught_thread_exception_is_logged(clean_logger, tmp_path):
    logs.setup_logging()

    def boom():
        raise RuntimeError("thread kaboom")

    t = threading.Thread(target=boom, name="worker-x")
    t.start()
    t.join()
    _flush(clean_logger)
    text = (tmp_path / "test.log").read_text(encoding="utf-8")
    assert "thread kaboom" in text
    assert "worker-x" in text


def test_setup_is_idempotent(clean_logger):
    logs.setup_logging()
    logs.setup_logging()
    assert len(clean_logger.handlers) == 1


def test_show_fatal_error_never_raises(capsys, monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    logs.show_fatal_error("Title", "Message body")
    assert "Message body" in capsys.readouterr().err
