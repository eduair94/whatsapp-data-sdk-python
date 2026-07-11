"""Small helpers: phone normalization and query building."""

from __future__ import annotations

import re
from typing import Dict, Mapping, Optional, Union
from urllib.parse import urlencode

from .errors import ValidationError

QueryValue = Union[str, int, float, bool, None]

_NON_DIGITS = re.compile(r"[^0-9]")


def to_digits(value: str) -> str:
    """Normalize a phone number to digits only (no ``+``, spaces, punctuation).

    This is the format the path-based endpoints (``/number/:n``, ``/carrier/:n``,
    ...) expect. Raises :class:`ValidationError` if nothing usable remains.
    """
    digits = _NON_DIGITS.sub("", str(value))
    if not digits:
        raise ValidationError(f"Invalid phone number: {value!r}")
    return digits


def to_e164(value: str) -> str:
    """Normalize a phone number to E.164 (``+`` followed by digits).

    The bulk-DB endpoints validate with libphonenumber and reject values
    without the leading ``+``.
    """
    return "+" + to_digits(value)


def build_query(params: Mapping[str, QueryValue]) -> str:
    """Build a query string, dropping ``None`` and encoding booleans as the
    API's ``"1"`` flag (``False`` is omitted). Returns ``""`` when empty."""
    pairs: Dict[str, str] = {}
    for key, value in params.items():
        if value is None:
            continue
        if isinstance(value, bool):
            if value:
                pairs[key] = "1"
        else:
            pairs[key] = str(value)
    qs = urlencode(pairs)
    return f"?{qs}" if qs else ""


def redact_url(url: str) -> str:
    """Strip the query string — safe to place in errors/logs."""
    return url.split("?", 1)[0]


def parse_retry_after(value: Optional[str], max_ms: int = 60_000) -> Optional[int]:
    """Parse a ``Retry-After`` header (delta-seconds or HTTP-date) into ms."""
    if not value:
        return None
    trimmed = value.strip()
    if trimmed.isdigit():
        return min(int(trimmed) * 1000, max_ms)
    try:
        from email.utils import parsedate_to_datetime

        when = parsedate_to_datetime(trimmed)
    except (TypeError, ValueError):
        return None
    if when is None:
        return None
    import datetime as _dt

    now = _dt.datetime.now(when.tzinfo) if when.tzinfo else _dt.datetime.now()
    delta_ms = int((when - now).total_seconds() * 1000)
    if delta_ms > 0:
        return min(delta_ms, max_ms)
    return None
