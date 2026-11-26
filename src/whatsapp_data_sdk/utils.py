"""Small helpers: phone normalization and query building."""

from __future__ import annotations

import re
from typing import List, Mapping, Optional, Sequence, Tuple, Union
from urllib.parse import urlencode

from .errors import ValidationError

#: A query value: a scalar, a boolean flag, or a list of strings that is sent
#: as the key repeated once per item (``has=phones&has=emails``).
QueryValue = Union[str, int, float, bool, None, Sequence[str]]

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
    API's ``"1"`` flag (``False`` is omitted). A list or tuple is sent as the
    key repeated once per item (``has=phones&has=emails``); an empty one is
    dropped. Returns ``""`` when empty."""
    pairs: List[Tuple[str, str]] = []
    for key, value in params.items():
        if value is None:
            continue
        if isinstance(value, bool):
            if value:
                pairs.append((key, "1"))
        elif isinstance(value, (list, tuple)):
            pairs.extend((key, str(item)) for item in value if item is not None)
        else:
            pairs.append((key, str(value)))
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
