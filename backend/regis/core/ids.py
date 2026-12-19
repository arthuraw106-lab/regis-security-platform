"""UUIDv7 identifier generation (doc 03 §6, doc 07 §0).

UUIDv7 is time-ordered: 48-bit big-endian unix ms timestamp + random.
Implemented locally via `uuid_utils` so no DB extension is required.
"""

from __future__ import annotations

import uuid_utils

UUIDv7 = str  # semantic alias; all ids are UUIDv7 strings


def new_id() -> UUIDv7:
    """Generate a new UUIDv7 as a canonical lowercase string."""
    return str(uuid_utils.uuid7())


def is_uuidv7(value: str) -> bool:
    """Check that a string is a valid UUID (v1..v8 accepted for legacy rows; v7 for new)."""
    try:
        uuid_utils.parse_uud(value) if hasattr(uuid_utils, "parse_uud") else _parse(value)
    except Exception:
        return False
    return True


def _parse(value: str) -> None:
    import uuid

    uuid.UUID(value)


def uuid7_timestamp_ms(value: str) -> int | None:
    """Extract the embedded unix-ms timestamp of a UUIDv7, if parseable."""
    try:
        u = _to_uuid(value)
    except Exception:
        return None
    if u.version != 7:
        return None
    return (u.time_low | (u.time_mid << 32) | (u.time_hi_version << 48)) >> 12


def _to_uuid(value: str):
    import uuid

    return uuid.UUID(value)
