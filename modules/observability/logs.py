"""Technical logs: one JSON object per line, with context and field redaction.

Design and the alternatives that were turned down: section 2.8 of
``docs/architecture/observabilidad-alternativas.md``.

- Modules only do ``log = get_logger(__name__)`` and never configure anything.
- Only the entry points (the scripts that start the reader, the gateway and the
  dashboard) call ``setup_logging(component)``.
- The message is always a fixed sentence; the data goes in named fields:
  ``log.info("burst accepted", messages=3)``, never ``f"burst from {username}"``.
- ``with log_context(run_id=42):`` adds fields to everything logged inside,
  in any module, without passing them around.
"""

import json
import logging
import logging.config
import os
import subprocess
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]

ALLOWED_FIELDS = frozenset(
    {
        # Ids
        "account_id",
        "conversation_external_id",
        "conversation_id",
        "run_id",
        # Counts and measures
        "attempt",
        "conversations",
        "duration_ms",
        "latency_ms",
        "messages",
        "pages",
        # Other
        "executable",
        "span",
    }
)
"""Fields logged with their value; any other field is logged as ``[REDACTED]`` (2.8.6).

Before adding a field, check that it can never hold customer data (names,
usernames, message texts). A test fails if the pipeline logs ``[REDACTED]``,
so the decision is made in the pull request that adds the field.
"""

REDACTED = "[REDACTED]"

_context: ContextVar[Mapping[str, Any]] = ContextVar("log_context", default={})


@contextmanager
def log_context(**fields: Any) -> Iterator[None]:
    """Adds ``fields`` to every log written inside the block, in any module.

    Contexts nest (an inner one adds to or overrides the outer one) and each
    thread or asyncio task sees its own, so two bursts never get mixed up.
    """
    token = _context.set({**_context.get(), **fields})
    try:
        yield
    finally:
        _context.reset(token)


@contextmanager
def span(name: str, **fields: Any) -> Iterator[None]:
    """Runs the block with ``fields`` as context and logs how long it took.

    For now it only measures and logs; with OpenTelemetry it will become a real
    span without changing the calls (section 8.3).
    """
    start = time.perf_counter()
    with log_context(**fields):
        try:
            yield
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 1)
            _span_log.info("span finished", span=name, duration_ms=duration_ms)


class Logger:
    """``logging.Logger`` with named fields: ``log.info("burst accepted", messages=3)``.

    ``exc_info`` takes an exception (or ``True`` inside an ``except``). With
    ``warning`` only its type and message are logged: an expected error that is
    already handled. ``exception`` (inside an ``except``) also logs the traceback:
    an unexpected error that someone has to look at (2.8.7).
    """

    def __init__(self, name: str):
        self._logger = logging.getLogger(name)

    def debug(self, msg: str, /, **fields: Any) -> None:
        self._log(logging.DEBUG, msg, fields)

    def info(self, msg: str, /, **fields: Any) -> None:
        self._log(logging.INFO, msg, fields)

    def warning(self, msg: str, /, *, exc_info: BaseException | bool | None = None, **fields: Any) -> None:
        self._log(logging.WARNING, msg, fields, exc_info)

    def error(self, msg: str, /, *, exc_info: BaseException | bool | None = None, **fields: Any) -> None:
        self._log(logging.ERROR, msg, fields, exc_info)

    def exception(self, msg: str, /, **fields: Any) -> None:
        self._log(logging.ERROR, msg, fields, True)

    def _log(self, level: int, msg: str, fields: dict[str, Any], exc_info=None) -> None:
        if self._logger.isEnabledFor(level):
            # stacklevel=3: the record points to whoever called info(), not to here.
            self._logger.log(level, msg, exc_info=exc_info, extra={"log_fields": fields}, stacklevel=3)


def get_logger(name: str) -> Logger:
    """The logger of a module: ``log = get_logger(__name__)``."""
    return Logger(name)


_span_log = get_logger(__name__)


class ContextFilter(logging.Filter):
    """Copies the process context (component, version) and the current
    ``log_context`` onto each record. It goes on the handlers, so it also covers
    records from third-party libraries."""

    def __init__(self, component: str, version: str):
        super().__init__()
        self._process = {"component": component, "version": version}

    def filter(self, record: logging.LogRecord) -> bool:
        record.process_context = self._process
        record.log_context = _context.get()
        return True


class JsonFormatter(logging.Formatter):
    """One JSON object per line. Fields outside ``ALLOWED_FIELDS`` are redacted."""

    def format(self, record: logging.LogRecord) -> str:
        event = {
            "ts": _format_time(record.created),
            "level": record.levelname,
            "msg": record.getMessage(),
            "logger": record.name,
        }
        event.update(getattr(record, "process_context", {}))
        for fields in (getattr(record, "log_context", {}), getattr(record, "log_fields", {})):
            for key, value in fields.items():
                # setdefault: a field never overwrites ts, level, msg...
                event.setdefault(key, value if key in ALLOWED_FIELDS else REDACTED)
        if record.exc_info and record.exc_info[1] is not None:
            error = record.exc_info[1]
            event["error_type"] = type(error).__name__
            event["error_message"] = str(error)
            if record.levelno >= logging.ERROR:
                # Includes chained exceptions; json.dumps escapes the line breaks.
                event["traceback"] = self.formatException(record.exc_info)
        return json.dumps(event, ensure_ascii=False, default=str)


def _format_time(created: float) -> str:
    """Same format as the database (``to_db_time``): ``2026-11-10T14:30:00.000Z``."""
    moment = datetime.fromtimestamp(created, UTC)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.") + f"{moment.microsecond // 1000:03d}Z"


def code_version() -> str:
    """``APP_VERSION``; if not set, the git commit (``-dirty`` with uncommitted
    changes); if git is not available, ``"unknown"``."""
    version = os.environ.get("APP_VERSION")
    if version:
        return version
    try:
        commit = _git("rev-parse", "--short", "HEAD").stdout.strip()
        dirty = _git("diff", "--quiet", "HEAD", check=False).returncode != 0
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return f"{commit}-dirty" if dirty else commit


def _git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, timeout=5, check=check
    )


def setup_logging(component: str) -> None:
    """Configures logging for the whole process. Only entry points call it.

    - Always to stderr; whoever starts the process decides where it goes
      (Docker, journald, a cron redirection).
    - If ``LOG_DIR`` is set, also to ``<LOG_DIR>/<component>.log``, rotated at
      midnight (UTC), keeping 14 days. Relative paths are relative to the repo root.
    - Level from ``LOG_LEVEL`` (``INFO`` by default).
    """
    handlers: dict[str, dict[str, Any]] = {
        "stderr": {"class": "logging.StreamHandler", "formatter": "json", "filters": ["context"]},
    }
    log_dir = os.environ.get("LOG_DIR")
    if log_dir:
        path = Path(log_dir)
        if not path.is_absolute():
            path = REPO_ROOT / path
        path.mkdir(parents=True, exist_ok=True)
        handlers["file"] = {
            "class": "logging.handlers.TimedRotatingFileHandler",
            "filename": str(path / f"{component}.log"),
            "when": "midnight",
            "utc": True,
            "backupCount": 14,
            "encoding": "utf-8",
            "formatter": "json",
            "filters": ["context"],
        }
    logging.config.dictConfig(
        {
            "version": 1,
            # Modules create their loggers when imported, before this runs.
            "disable_existing_loggers": False,
            "filters": {
                "context": {"()": ContextFilter, "component": component, "version": code_version()}
            },
            "formatters": {"json": {"()": JsonFormatter}},
            "handlers": handlers,
            "root": {"level": (os.environ.get("LOG_LEVEL") or "INFO").upper(), "handlers": list(handlers)},
        }
    )
