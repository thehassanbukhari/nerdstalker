import logging
import sys
import threading
from logging.handlers import RotatingFileHandler

from .config import DATA_DIR

LOG_PATH = DATA_DIR / "nerdstalker.log"


def setup_logging():
    """Log to a rotating file and capture uncaught exceptions in any thread.
    A windowed app has no console, so this file is the only trace of a failure."""
    logger = logging.getLogger("nerdstalker")
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    handler = RotatingFileHandler(LOG_PATH, maxBytes=500_000, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(threadName)s] %(message)s"))
    logger.addHandler(handler)

    def log_uncaught(exc_type, exc, tb):
        logger.critical("Uncaught exception", exc_info=(exc_type, exc, tb))

    def log_thread(args):
        name = args.thread.name if args.thread else "unknown"
        logger.critical(
            "Uncaught exception in thread %s", name,
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )

    sys.excepthook = log_uncaught
    threading.excepthook = log_thread
    return logger


def show_fatal_error(title, message):
    """Native message box on Windows, stderr elsewhere. Never raises."""
    try:
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, message, title, 0x10)
        else:
            print(f"{title}: {message}", file=sys.stderr)
    except Exception:
        pass
