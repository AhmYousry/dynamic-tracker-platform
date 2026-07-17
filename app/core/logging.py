"""Structured logging configuration.

A single `setup_logging()` call wires `structlog` on top of stdlib `logging`.
Use `get_logger(__name__)` everywhere to get a bound logger; in JSON mode the
output is machine-parseable for log aggregators, otherwise it's human-friendly.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

import structlog

from app.core.config import settings


def setup_logging() -> None:
    timestamper = structlog.processors.TimeStamper(fmt="iso", utc=True)

    # NOTE: `add_logger_name` is intentionally omitted — it reads `.name` off a
    # stdlib logger, but we use `PrintLoggerFactory` (whose logger has no
    # `.name`). The logger name is instead bound explicitly in `get_logger()`.
    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        timestamper,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    if settings.log_json:
        renderer: structlog.types.Processor = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer(colors=sys.stderr.isatty())

    structlog.configure(
        processors=[*shared_processors, renderer],
        wrapper_class=structlog.make_filtering_bound_logger(
            logging.getLevelNamesMapping().get(settings.log_level.upper(), logging.INFO)
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Bridge stdlib logging (used by uvicorn, sqlalchemy, etc.) into stderr at
    # the same level so library logs aren't silently dropped.
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stderr,
        level=settings.log_level.upper(),
        force=True,
    )

    # Quiet down chatty libraries unless debug.
    if not settings.debug:
        for noisy in ("sqlalchemy.engine", "uvicorn.access"):
            logging.getLogger(noisy).setLevel(logging.WARNING)


def get_logger(name: str | None = None, **initial_context: Any) -> structlog.stdlib.BoundLogger:
    log = structlog.get_logger(name)
    # Bind the module name as `logger` so it appears in output (replacing what
    # the omitted `add_logger_name` processor would have added).
    if name:
        log = log.bind(logger=name)
    if initial_context:
        log = log.bind(**initial_context)
    return log
