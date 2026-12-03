"""whatsapp-data-sdk — Python client for the WhatsApp Data API.

Official SDK for https://whatsapp.checkleaked.cc (also on RapidAPI).
"""

from __future__ import annotations

from .client import WhatsAppDataClient
from .config import (
    PROXY_BASE_URL,
    RAPIDAPI_CACHE_HOST,
    RAPIDAPI_LIVE_HOST,
    Channel,
    ResolvedConfig,
    resolve_config,
)
from .errors import (
    AuthError,
    HttpError,
    NetworkError,
    RateLimitError,
    TimeoutError,
    ValidationError,
    WhatsAppDataError,
)
from .types import PictureResult
from .utils import to_digits, to_e164

__version__ = "1.3.0"

__all__ = [
    "WhatsAppDataClient",
    "resolve_config",
    "ResolvedConfig",
    "Channel",
    "PROXY_BASE_URL",
    "RAPIDAPI_LIVE_HOST",
    "RAPIDAPI_CACHE_HOST",
    "WhatsAppDataError",
    "HttpError",
    "AuthError",
    "RateLimitError",
    "NetworkError",
    "TimeoutError",
    "ValidationError",
    "PictureResult",
    "to_digits",
    "to_e164",
    "__version__",
]
