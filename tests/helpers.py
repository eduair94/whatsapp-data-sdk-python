"""Test doubles: a fake requests-style session with queued responses."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from whatsapp_data_sdk import WhatsAppDataClient


class FakeResponse:
    def __init__(self, status_code: int, content: bytes, headers: Dict[str, str]):
        self.status_code = status_code
        self.content = content
        self.headers = headers

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 300


class FakeSession:
    """Returns queued responses in order; repeats the last when exhausted."""

    def __init__(self, responses: List[Dict[str, Any]]):
        self._responses = responses
        self.calls: List[Dict[str, Any]] = []
        self._i = 0

    def request(
        self,
        method: str,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        data: Any = None,
        timeout: Any = None,
    ) -> FakeResponse:
        self.calls.append(
            {
                "method": method,
                "url": url,
                "headers": headers or {},
                "body": json.loads(data) if data else None,
                "timeout": timeout,
            }
        )
        spec = self._responses[min(self._i, len(self._responses) - 1)]
        self._i += 1
        status = spec.get("status", 200)
        if "bytes" in spec:
            content = spec["bytes"]
            ct = spec.get("content_type", "image/jpeg")
        elif "json" in spec:
            content = json.dumps(spec["json"]).encode("utf-8")
            ct = "application/json"
        else:
            content = b""
            ct = spec.get("content_type", "")
        resp_headers = {"content-type": ct}
        resp_headers.update(spec.get("headers", {}))
        return FakeResponse(status, content, resp_headers)


def make(responses: List[Dict[str, Any]], **kwargs: Any):
    session = FakeSession(responses)
    client = WhatsAppDataClient("test-key", session=session, **kwargs)
    return client, session
