"""Thin HTTP layer over ``requests``.

Builds URLs, injects auth headers, enforces a timeout, retries transient
failures, and maps responses to the SDK error taxonomy.
"""

from __future__ import annotations

import json as _json
import time
from dataclasses import dataclass
from typing import Any, Mapping, Optional

from .config import Channel, ResolvedConfig
from .errors import (
    AuthError,
    HttpError,
    NetworkError,
    RateLimitError,
    TimeoutError,
    WhatsAppDataError,
)
from .utils import QueryValue, build_query, parse_retry_after, redact_url

#: Longest wait a ``Retry-After`` imposes before an automatic retry, in seconds.
MAX_RETRY_WAIT_S = 30.0


@dataclass
class RawResponse:
    status: int
    ok: bool
    headers: Mapping[str, str]
    data: Any
    content: bytes
    content_type: str


class HttpTransport:
    def __init__(self, config: ResolvedConfig) -> None:
        self.config = config

    def request(
        self,
        channel: Channel,
        path: str,
        *,
        method: str = "GET",
        query: Optional[Mapping[str, QueryValue]] = None,
        body: Any = None,
        accept: str = "json",
        allow404: bool = False,
        retries: Optional[int] = None,
        timeout: Optional[float] = None,
    ) -> RawResponse:
        method = method.upper()
        # Non-idempotent POSTs are NOT auto-retried by default (a request the
        # server already processed but answered with a 5xx would be re-sent,
        # double-spending quota). GET is safe to retry.
        if retries is None:
            eff_retries = self.config.retries if method == "GET" else 0
        else:
            eff_retries = max(0, retries)
        timeout_s = timeout if timeout is not None else self.config.timeout_s

        url = channel.base_url + path + (build_query(query) if query else "")

        headers = {
            "x-rapidapi-key": self.config.api_key,
            "accept": "*/*" if accept == "bytes" else "application/json",
            "user-agent": self.config.user_agent,
        }
        if channel.host:
            headers["x-rapidapi-host"] = channel.host

        last_error: Optional[WhatsAppDataError] = None
        for attempt in range(eff_retries + 1):
            if attempt > 0:
                time.sleep(self._retry_delay(last_error, attempt))
            try:
                return self._attempt(
                    url, method, headers, body, accept, allow404, timeout_s
                )
            except WhatsAppDataError as err:
                last_error = err
                if not self._is_retryable(err) or attempt == eff_retries:
                    raise
        assert last_error is not None  # loop always returns or raises
        raise last_error

    def _attempt(
        self,
        url: str,
        method: str,
        headers: Mapping[str, str],
        body: Any,
        accept: str,
        allow404: bool,
        timeout_s: float,
    ) -> RawResponse:
        req_headers = dict(headers)
        data = None
        if body is not None and method != "GET":
            data = _json.dumps(body)
            req_headers["content-type"] = "application/json"

        try:
            resp = self.config.session.request(
                method,
                url,
                headers=req_headers,
                data=data,
                timeout=timeout_s,
            )
        except Exception as err:  # noqa: BLE001 - normalized below
            raise self._to_transport_error(err, url)

        content: bytes = resp.content or b""
        resp_headers = resp.headers or {}
        content_type = resp_headers.get("content-type", "") if resp_headers else ""

        parsed: Any = content if accept == "bytes" else _decode_json(content, content_type)
        status = resp.status_code
        ok = 200 <= status < 300

        raw = RawResponse(
            status=status,
            ok=ok,
            headers=resp_headers,
            data=parsed,
            content=content,
            content_type=content_type,
        )
        if ok or (status == 404 and allow404):
            return raw

        # Always surface a decoded JSON error body (even in bytes mode).
        error_body = _decode_json(content, content_type) if accept == "bytes" else parsed
        raise self._to_http_error(status, error_body, redact_url(url), resp_headers)

    def _to_transport_error(self, err: Exception, url: str) -> WhatsAppDataError:
        try:
            import requests

            if isinstance(err, requests.exceptions.Timeout):
                return TimeoutError(
                    f"Request timed out after {self.config.timeout_s}s",
                    url=redact_url(url),
                )
        except Exception:  # pragma: no cover - requests always importable here
            pass
        return NetworkError(f"Network request failed: {err}", url=redact_url(url))

    def _to_http_error(
        self, status: int, body: Any, url: str, headers: Mapping[str, str]
    ) -> HttpError:
        detail = _extract_message(body) or f"HTTP {status}"
        if status in (401, 403):
            return AuthError(
                f"Authentication failed: {detail}", status=status, body=body, url=url
            )
        if status == 429:
            retry_after = headers.get("retry-after") if headers else None
            return RateLimitError(
                f"Rate limit exceeded: {detail}",
                status=status,
                body=body,
                url=url,
                retry_after_ms=parse_retry_after(retry_after),
            )
        retry_after_ms = None
        if status == 503:
            retry_after_ms = parse_retry_after(headers.get("retry-after") if headers else None)
        return HttpError(
            f"Request failed ({status}): {detail}",
            status=status,
            body=body,
            url=url,
            retry_after_ms=retry_after_ms,
        )

    def _retry_delay(self, err: Optional[WhatsAppDataError], attempt: int) -> float:
        """Seconds before retry number ``attempt``.

        The server's ``Retry-After`` on a 429 or 503 (at most MAX_RETRY_WAIT_S),
        else exponential backoff from ``retry_delay``.
        """
        if (
            isinstance(err, HttpError)
            and err.status in (429, 503)
            and err.retry_after_ms is not None
        ):
            return min(err.retry_after_ms / 1000.0, MAX_RETRY_WAIT_S)
        return self.config.retry_delay_s * (2 ** (attempt - 1))

    def _is_retryable(self, err: WhatsAppDataError) -> bool:
        if isinstance(err, (TimeoutError, NetworkError, RateLimitError)):
            return True
        # A 504 TOO_BROAD (search too broad to finish in time) fails the same
        # way again: the query needs more words or filters, not another attempt.
        if (
            isinstance(err, HttpError)
            and err.status == 504
            and isinstance(err.body, dict)
            and err.body.get("code") == "TOO_BROAD"
        ):
            return False
        if isinstance(err, HttpError) and err.status and err.status >= 500:
            return True
        return False


def _decode_json(content: bytes, content_type: str) -> Any:
    if not content:
        return None
    text = content.decode("utf-8", errors="replace")
    if not text:
        return None
    if "application/json" in content_type or _looks_like_json(text):
        try:
            return _json.loads(text)
        except ValueError:
            return text
    return text


def _looks_like_json(text: str) -> bool:
    t = text.lstrip()
    return t.startswith("{") or t.startswith("[")


def _extract_message(body: Any) -> Optional[str]:
    if isinstance(body, str):
        return body[:300]
    if isinstance(body, dict):
        for key in ("error", "message", "detail", "msg"):
            value = body.get(key)
            if isinstance(value, str):
                return value
    return None
