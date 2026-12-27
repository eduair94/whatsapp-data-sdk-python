"""Shape of the balance and usage of an API key."""

from __future__ import annotations

from typing import List, Optional, TypedDict


class KeyRequests(TypedDict):
    total: int
    used: int
    left: int


class KeyForecast(TypedDict):
    per_day: float
    runs_out_on: Optional[str]


class KeyUsageDay(TypedDict):
    day: str
    requests: int
    charged: int


class KeyUsageEndpoint(TypedDict, total=False):
    endpoint: str
    requests: int
    charged: int
    nothing_found: Optional[int]
    invalid: Optional[int]
    failed: Optional[int]
    average_ms: Optional[int]


class KeyRefused(TypedDict, total=False):
    too_fast: int
    used_up: int
    ended: int


class KeyUsagePeriod(TypedDict, total=False):
    days: int
    #: Requests made, charged or not.
    requests: int
    charged: int
    #: Zeros before this day are unknown: nothing was recorded for the key yet.
    recorded_since: Optional[str]
    #: Before this day only the charged requests were recorded.
    charged_only_before: Optional[str]
    by_day: List[KeyUsageDay]
    by_endpoint: List[KeyUsageEndpoint]
    #: Requests refused before they were made.
    refused: KeyRefused


class KeyUsage(TypedDict, total=False):
    """Balance and usage of an API key. Reading it is free: it takes nothing from the balance."""

    plan: Optional[str]
    #: ``active``, ``used_up`` (no requests left) or ``ended`` (the key reached its last day).
    status: str
    requests: KeyRequests
    per_second: Optional[float]
    ends_at: Optional[str]
    refills_at: Optional[str]
    last_used_on: Optional[str]
    #: ``None`` before a full day of use.
    forecast: Optional[KeyForecast]
    #: ``None`` when it cannot be read at this moment.
    usage: Optional[KeyUsagePeriod]
    #: Page where a person sees the same.
    panel: str
