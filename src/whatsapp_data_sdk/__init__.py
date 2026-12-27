"""whatsapp-data-sdk — Python client for the WhatsApp Data API.

Official SDK for https://whatsapp.checkleaked.cc (also on RapidAPI).
"""

from __future__ import annotations

from .client import WhatsAppDataClient
from .config import (
    PROXY_BASE_URL,
    RAPIDAPI_CACHE_HOST,
    RAPIDAPI_LIVE_HOST,
    SDK_VERSION,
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
from .key_usage import KeyUsage
from .types import PictureResult
from .utils import to_digits, to_e164

__version__ = SDK_VERSION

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
    "KeyUsage",
    "PictureResult",
    "to_digits",
    "to_e164",
    "__version__",
]
