"""PII redaction for structured logs (doc 03 §6, doc 18 §3).

Redacts: emails, IPs, API keys (sk-...,Bearer...), JWTs, credit cards,
internal IDs (UUIDs in specific fields), Authorization headers.
Configurable via ENV: REGIS_REDACT_EXTRA_PATTERNS (JSON list of regexes).
"""

from __future__ import annotations

import contextvars
import json
import logging
import os
import re
from typing import Any

# Pre-compiled patterns for performance
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
IPV6_RE = re.compile(
    r"\b(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}\b"
)
# Common API key prefixes
API_KEY_RE = re.compile(
    r"\b(?:sk|pk|rk|ak|bk|rk)_[A-Za-z0-9]{20,}\b"
)
# Bearer tokens
BEARER_RE = re.compile(r"Bearer\s+[A-Za-z0-9._-]{20,}", re.IGNORECASE)
# JWTs (three base64url parts separated by dots)
JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b")
# Credit cards (basic Luhn-agnostic pattern)
CC_RE = re.compile(r"\b(?:\d[ -]*?){13,16}\b")
# UUIDs (standard format)
UUID_RE = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b",
    re.IGNORECASE,
)
# Authorization header values
AUTH_HEADER_RE = re.compile(
    r"(?i)(authorization|x-api-key|x-auth-token)\s*[:=]\s*[^\s,}]+"
)

DEFAULT_PATTERNS = [
    (EMAIL_RE, "[EMAIL]"),
    (IPV4_RE, "[IP]"),
    (IPV6_RE, "[IP]"),
    (API_KEY_RE, "[API_KEY]"),
    (BEARER_RE, "Bearer [REDACTED]"),
    (JWT_RE, "[JWT]"),
    (CC_RE, "[CREDIT_CARD]"),
    (UUID_RE, "[UUID]"),
    (AUTH_HEADER_RE, r"\1=[REDACTED]"),
]

_extra_patterns: list[tuple[re.Pattern, str]] = []


def _load_extra_patterns() -> None:
    global _extra_patterns
    raw = os.getenv("REGIS_REDACT_EXTRA_PATTERNS")
    if not raw:
        return
    try:
        arr = json.loads(raw)
        for item in arr:
            if isinstance(item, list) and len(item) == 2:
                _extra_patterns.append((re.compile(item[0]), item[1]))
    except json.JSONDecodeError:
        pass


_load_extra_patterns()

ALL_PATTERNS = DEFAULT_PATTERNS + _extra_patterns


def redact(text: str) -> str:
    """Redact PII from a single string."""
    for pattern, repl in ALL_PATTERNS:
        text = pattern.sub(repl, text)
    return text


def redact_dict(obj: dict[str, Any], *, keys_to_redact: set[str] | None = None) -> dict[str, Any]:
    """Redact PII from dict values; optionally force-redact specific keys."""
    if keys_to_redact is None:
        keys_to_redact = {"password", "secret", "token", "api_key", "authorization"}
    out = {}
    for k, v in obj.items():
        if k.lower() in keys_to_redact:
            out[k] = "[REDACTED]"
        elif isinstance(v, str):
            out[k] = redact(v)
        elif isinstance(v, dict):
            out[k] = redact_dict(v, keys_to_redact=keys_to_redact)
        elif isinstance(v, list):
            out[k] = [
                redact_dict(i, keys_to_redact=keys_to_redact) if isinstance(i, dict) else redact(i) if isinstance(i, str) else i
                for i in v
            ]
        else:
            out[k] = v
    return out


class RedactingFormatter(logging.Formatter):
    """logging.Formatter that redacts PII from every log record."""

    def format(self, record: logging.LogRecord) -> str:
        # Redact the message
        if isinstance(record.msg, str):
            record.msg = redact(record.msg)
        # Redact args if they're strings
        if record.args:
            record.args = tuple(redact(a) if isinstance(a, str) else a for a in record.args)
        return super().format(record)


# Contextvar to carry correlation-id into log records without extra args
_correlation_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "regis_correlation_id", default=None
)


def set_correlation_id(cid: str | None) -> contextvars.Token[str | None]:
    return _correlation_id_var.set(cid)


def get_correlation_id() -> str | None:
    return _correlation_id_var.get()


class CorrelationIdFilter(logging.Filter):
    """Inject correlation_id into every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        cid = get_correlation_id()
        if cid:
            record.correlation_id = cid
        return True