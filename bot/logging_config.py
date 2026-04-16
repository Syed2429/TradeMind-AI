# bot/logging_config.py
# Responsibility: Configure and return a named logger that writes to both
#                 a RotatingFileHandler (DEBUG) and a StreamHandler (INFO).

import logging
import os
import sys
from logging.handlers import RotatingFileHandler


class SafeRotatingFileHandler(RotatingFileHandler):
    """Rotating file handler that skips rollover when file is locked.

    On Windows, multiple running processes (CLI + backend) may briefly lock the
    same log file during rotation. In that case we keep writing to the current
    file and retry rotation on a future emit.
    """

    def doRollover(self) -> None:
        try:
            super().doRollover()
        except PermissionError:
            # Another process currently owns the file handle; skip this rollover.
            return

# ── Constants ──────────────────────────────────────────────────────────────────
LOGS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
LOG_FILE = os.path.join(LOGS_DIR, "trading_bot.log")

MAX_BYTES = 5 * 1024 * 1024   # 5 MB per file
BACKUP_COUNT = 3               # keep 3 rotated backups

FILE_FORMAT = "[%(asctime)s] [%(levelname)-8s] [%(name)s] - %(message)s"
CONSOLE_FORMAT = "[%(levelname)s] %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# Track which loggers we have already configured to avoid duplicate handlers
# when get_logger() is called multiple times with the same name.
_configured: set[str] = set()


def get_logger(name: str) -> logging.Logger:
    """Return a named logger with file (DEBUG) + console (INFO) handlers.

    The ``logs/`` directory is created automatically if it does not exist.
    Calling this function multiple times with the same *name* is safe —
    handlers are only added once.

    Args:
        name: Logger name (pass ``__name__`` from the calling module).

    Returns:
        A configured :class:`logging.Logger` instance.
    """
    logger = logging.getLogger(name)

    # Already configured — return as-is to avoid duplicate handlers.
    if name in _configured:
        return logger

    logger.setLevel(logging.DEBUG)          # capture everything at logger level

    # ── File handler (DEBUG, rotating) ─────────────────────────────────────────
    os.makedirs(LOGS_DIR, exist_ok=True)    # create logs/ if absent

    file_handler = SafeRotatingFileHandler(
        LOG_FILE,
        maxBytes=MAX_BYTES,
        backupCount=BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(FILE_FORMAT, datefmt=DATE_FORMAT))

    # ── Console handler (INFO → stdout) ────────────────────────────────────────
    # Writing to stdout (not the default stderr) prevents PowerShell from
    # treating log lines as errors and producing a spurious non-zero exit code.
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(logging.Formatter(CONSOLE_FORMAT))

    # ── Attach & mark as configured ────────────────────────────────────────────
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    logger.propagate = False                # don't bubble up to root logger

    _configured.add(name)
    return logger
