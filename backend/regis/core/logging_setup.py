"""Structured logging setup (doc 03 §6, doc 18 §3).

- JSON output by default, human-readable with REGIS_LOG_PRETTY=1
- Correlation-id injected via contextvar
- PII redaction via RedactingFormatter
- structlog integration for structured fields
- Log levels per module via REGIS_LOG_LEVEL_<MODULE>
"""

from __future__ import annotations

import contextlib
import logging
import logging.config
import os
from typing import TYPE_CHECKING, Any

import structlog

from regis.core.redaction import (
    CorrelationIdFilter,
    RedactingFormatter,
    get_correlation_id,
    set_correlation_id,
)

if TYPE_CHECKING:
    import contextvars

# Default log level for modules not explicitly configured
DEFAULT_LOG_LEVEL = os.getenv("REGIS_LOG_LEVEL", "INFO").upper()

# Parse per-module levels: REGIS_LOG_LEVEL_MODULE=DEBUG
MODULE_LEVELS: dict[str, int] = {}
for k, v in os.environ.items():
    if k.startswith("REGIS_LOG_LEVEL_"):
        module = k[len("REGIS_LOG_LEVEL_"):].lower().replace("_", ".")
        with contextlib.suppress(AttributeError):
            MODULE_LEVELS[module] = getattr(logging, v.upper())


def _json_renderer(_, __, event_dict: dict[str, Any]) -> str:
    import json

    # Ensure correlation_id is present
    cid = get_correlation_id()
    if cid and "correlation_id" not in event_dict:
        event_dict["correlation_id"] = cid
    return json.dumps(event_dict, ensure_ascii=False)


def _console_renderer(_, __, event_dict: dict[str, Any]) -> str:
    # Human-readable: timestamp level [correlation_id] message key=val ...
    ts = event_dict.pop("timestamp", "")
    level = event_dict.pop("level", "").upper()
    cid = event_dict.pop("correlation_id", "")
    msg = event_dict.pop("event", "")
    extra = " ".join(f"{k}={v}" for k, v in event_dict.items())
    parts = [ts, level]
    if cid:
        parts.append(f"[{cid}]")
    parts.append(msg)
    if extra:
        parts.append(extra)
    return " ".join(parts)


def configure_logging(
    *,
    level: str | None = None,
    json_output: bool | None = None,
    add_correlation_filter: bool = True,
) -> None:
    """Configure structlog + stdlib logging. Idempotent."""
    if json_output is None:
        json_output = os.getenv("REGIS_LOG_PRETTY", "0") != "1"

    effective_level = (level or DEFAULT_LOG_LEVEL).upper()

    # Build stdlib logging config
    handlers = {
        "console": {
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stdout",
            "formatter": "json" if json_output else "console",
            "filters": ["correlation_id"] if add_correlation_filter else [],
        }
    }

    formatters = {
        "json": {
            "()": RedactingFormatter,
            "format": "%(message)s",
        },
        "console": {
            "()": RedactingFormatter,
            "format": "%(message)s",
        },
    }

    filters = {
        "correlation_id": {
            "()": CorrelationIdFilter,
        }
    }

    loggers = {
        "": {"handlers": ["console"], "level": effective_level, "propagate": False},
        "uvicorn": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "uvicorn.error": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "uvicorn.access": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "sqlalchemy.engine": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "sqlalchemy.pool": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "asyncpg": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "httpx": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "redis": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    }

    # Apply per-module levels
    for module, lvl in MODULE_LEVELS.items():
        loggers[module] = {"handlers": ["console"], "level": logging.getLevelName(lvl), "propagate": False}

    config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": formatters,
        "filters": filters,
        "handlers": handlers,
        "loggers": loggers,
    }

    logging.config.dictConfig(config)

    # structlog configuration
    processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.dev.set_exc_info,
    ]

    if json_output:
        processors.append(_json_renderer)
    else:
        processors.append(_console_renderer)

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(getattr(logging, effective_level)),
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str | None = None) -> structlog.BoundLogger:
    """Get a structlog logger with the configured processors."""
    return structlog.get_logger(name)


# Convenience: bind correlation_id for the current async context
def bind_correlation_id(cid: str | None) -> contextvars.Token[str | None]:
    return set_correlation_id(cid)


def clear_correlation_id(token: contextvars.Token[str | None]) -> None:
    from regis.core.redaction import _correlation_id_var

    _correlation_id_var.reset(token)