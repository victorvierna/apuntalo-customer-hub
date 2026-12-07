"""Captures what the JSON logger writes, as setup_logging would configure it."""

import io
import json
import logging
from collections.abc import Iterator
from contextlib import contextmanager

from modules.observability.logs import ContextFilter, JsonFormatter


@contextmanager
def capture_logs(level: int = logging.DEBUG) -> Iterator[list[dict]]:
    """Yields a list that, when the block ends, holds every event logged inside it.

    Uses the real formatter and filter on a handler on the root logger, so it
    sees the logs of every module, like stderr in production.
    """
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    handler.addFilter(ContextFilter(component="test", version="test"))
    root = logging.getLogger()
    old_level = root.level
    root.addHandler(handler)
    root.setLevel(level)
    events: list[dict] = []
    try:
        yield events
    finally:
        root.removeHandler(handler)
        root.setLevel(old_level)
        # Every line has to be valid JSON on its own.
        events.extend(json.loads(line) for line in stream.getvalue().splitlines())
