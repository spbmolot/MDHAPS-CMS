"""Structured logging configuration with structlog"""

import logging
import sys

import structlog
from opentelemetry import trace
from structlog.types import Processor

from app.config import Settings


def add_trace_ids(logger, method_name: str, event_dict: dict) -> dict:
    """trace_id / span_id of the current OpenTelemetry span, if tracing is on (app/core/telemetry.py)."""
    context = trace.get_current_span().get_span_context()
    if context.is_valid:
        event_dict["trace_id"] = format(context.trace_id, "032x")
        event_dict["span_id"] = format(context.span_id, "016x")
    return event_dict


def configure_logging(settings: Settings) -> None:
    """Configure structured logging with structlog"""

    # Configure standard library logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.log_level),
    )

    # Default access messages include the full URL, including preview tokens,
    # webhook parameters and reader queries. Keep diagnostics at warning level.
    if not settings.is_development:
        for name in ("httpx", "httpcore", "uvicorn.access"):
            log = logging.getLogger(name)
            if log.getEffectiveLevel() < logging.WARNING:
                log.setLevel(logging.WARNING)

    # Shared processors for both dev and prod
    shared_processors: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        add_trace_ids,
        structlog.processors.StackInfoRenderer(),
    ]

    if settings.is_development:
        # Development: colored console output
        processors: list[Processor] = shared_processors + [
            structlog.dev.ConsoleRenderer(colors=True)
        ]
    else:
        # Production: JSON output
        processors = shared_processors + [
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ]

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Get a structured logger instance"""
    return structlog.get_logger(name)
