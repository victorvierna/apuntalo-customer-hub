"""Observability: how the system records what it does.

Every module uses this facade and never calls ``logging`` (or, later,
OpenTelemetry) directly, so the implementation can change without touching the
calls (``docs/architecture/observabilidad-alternativas.md``, 6.1).
"""

from .logs import get_logger, log_context, setup_logging, span

__all__ = ["get_logger", "log_context", "setup_logging", "span"]
