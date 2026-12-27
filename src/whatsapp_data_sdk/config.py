"""Client configuration: transports, hosts, and defaults."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from .errors import ValidationError

PROXY_BASE_URL = "https://whatsapp-proxy.checkleaked.cc"
RAPIDAPI_LIVE_HOST = "whatsapp-number-validator18.p.rapidapi.com"
RAPIDAPI_CACHE_HOST = "wp-data-db-only.p.rapidapi.com"
#: Version of this package (the same as in pyproject.toml).
SDK_VERSION = "1.4.0"
DEFAULT_USER_AGENT = "whatsapp-data-sdk-python/%s (+https://pypi.org/project/whatsapp-data-sdk/)" % SDK_VERSION


@dataclass(frozen=True)
class Channel:
    """A resolved endpoint target: base URL plus optional RapidAPI host header."""

    base_url: str
    host: Optional[str] = None


@dataclass
class ResolvedConfig:
    api_key: str
    transport: str
    live: Channel
    cache: Channel
    timeout_s: float
    retries: int
    retry_delay_s: float
    user_agent: str
    session: Any  # requests.Session, or any object with a compatible .request()


def _strip_trailing_slash(url: str) -> str:
    return url.rstrip("/")


def resolve_config(
    api_key: str,
    *,
    transport: str = "proxy",
    base_url: Optional[str] = None,
    cache_base_url: Optional[str] = None,
    rapidapi_host: Optional[str] = None,
    rapidapi_cache_host: Optional[str] = None,
    timeout: float = 60.0,
    retries: int = 2,
    retry_delay: float = 0.5,
    user_agent: Optional[str] = None,
    session: Any = None,
) -> ResolvedConfig:
    """Build a validated :class:`ResolvedConfig`.

    ``transport`` selects the host family:

    - ``"proxy"`` (default): the ``whatsapp-proxy.checkleaked.cc`` reverse proxy
      (one base URL; the cache lookup differs by path).
    - ``"rapidapi"``: live traffic to ``whatsapp-number-validator18.p.rapidapi.com`` and cache/DB-only
      traffic to ``wp-data-db-only.p.rapidapi.com`` (sets ``x-rapidapi-host``).
    """
    if not isinstance(api_key, str) or not api_key.strip():
        raise ValidationError("api_key is required")

    if transport not in ("proxy", "rapidapi"):
        raise ValidationError(
            f"Invalid transport: {transport!r}. Expected 'proxy' or 'rapidapi'."
        )

    if transport == "rapidapi":
        live_host = rapidapi_host or RAPIDAPI_LIVE_HOST
        cache_host = rapidapi_cache_host or RAPIDAPI_CACHE_HOST
        live = Channel(
            base_url=_strip_trailing_slash(base_url or f"https://{live_host}"),
            host=live_host,
        )
        cache = Channel(
            base_url=_strip_trailing_slash(cache_base_url or f"https://{cache_host}"),
            host=cache_host,
        )
    else:
        base = _strip_trailing_slash(base_url or PROXY_BASE_URL)
        live = Channel(base_url=base)
        # On the proxy the cache lookup is the same host, differentiated by path.
        cache = Channel(base_url=_strip_trailing_slash(cache_base_url or base))

    if session is None:
        import requests

        session = requests.Session()

    if timeout <= 0:
        raise ValidationError("timeout must be greater than 0")

    return ResolvedConfig(
        api_key=api_key.strip(),
        transport=transport,
        live=live,
        cache=cache,
        timeout_s=float(timeout),
        retries=max(0, int(retries)),
        retry_delay_s=float(retry_delay),
        user_agent=user_agent or DEFAULT_USER_AGENT,
        session=session,
    )
