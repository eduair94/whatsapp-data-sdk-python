"""Error taxonomy for the SDK.

Every failure surfaces as a :class:`WhatsAppDataError` (or a subclass), so a
single ``except WhatsAppDataError`` handles transport, HTTP and validation
problems uniformly.
"""

from __future__ import annotations

from typing import Any, Optional


class WhatsAppDataError(Exception):
    """Base error for all SDK failures."""

    def __init__(
        self,
        message: str,
        *,
        status: Optional[int] = None,
        body: Any = None,
        url: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        #: HTTP status code, or ``None`` for transport-level failures.
        self.status = status
        #: Parsed response body (when available).
        self.body = body
        #: Request URL that failed (query string stripped).
        self.url = url


class HttpError(WhatsAppDataError):
    """A non-2xx HTTP response."""

    def __init__(
        self,
        message: str,
        *,
        status: int,
        body: Any = None,
        url: Optional[str] = None,
        retry_after_ms: Optional[int] = None,
    ) -> None:
        super().__init__(message, status=status, body=body, url=url)
        #: Milliseconds the server asked to wait before retrying, from the
        #: ``Retry-After`` header of a 429 or 503 (``None`` without one).
        self.retry_after_ms = retry_after_ms


class AuthError(HttpError):
    """Authentication failed — missing, invalid, or unsubscribed key (401/403)."""


class RateLimitError(HttpError):
    """Rate limit exceeded (429). ``retry_after_ms`` comes from ``Retry-After``."""


class NetworkError(WhatsAppDataError):
    """A transport failure (connection reset, DNS) — no HTTP response."""


class TimeoutError(NetworkError):  # noqa: A001 - intentional public name
    """The request timed out before a response arrived."""


class ValidationError(WhatsAppDataError):
    """Invalid arguments supplied to an SDK method."""
