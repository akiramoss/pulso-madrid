"""Logging estructurado (JSON en producción, legible en local)."""

import logging
import os
import sys

import structlog


def setup_logging(level: str | None = None) -> None:
    lvl: str = level or os.getenv("PULSO_LOG_LEVEL") or "INFO"
    json_logs = os.getenv("PULSO_LOG_JSON", "false").lower() == "true"

    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=lvl)
    renderer = structlog.processors.JSONRenderer() if json_logs else structlog.dev.ConsoleRenderer()
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(lvl)),
    )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)
