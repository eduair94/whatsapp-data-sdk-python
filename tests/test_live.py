"""Live smoke tests. Skipped unless LIVE=1 and WA_API_KEY are set.

    WA_API_KEY=<key> LIVE=1 pytest tests/test_live.py
"""

import os

import pytest

from whatsapp_data_sdk import WhatsAppDataClient

API_KEY = os.environ.get("WA_API_KEY")
ENABLED = os.environ.get("LIVE") == "1" and bool(API_KEY)
NUMBER = os.environ.get("WA_TEST_NUMBER", "59898297150")

pytestmark = pytest.mark.skipif(not ENABLED, reason="set LIVE=1 and WA_API_KEY")


@pytest.fixture
def client() -> WhatsAppDataClient:
    return WhatsAppDataClient(
        API_KEY or "", transport=os.environ.get("WA_TRANSPORT", "proxy")
    )


def test_get_profile(client: WhatsAppDataClient) -> None:
    res = client.get_profile(NUMBER, ignore_profile_pic=True)
    assert isinstance(res.get("number"), str)


def test_not_found_resolves(client: WhatsAppDataClient) -> None:
    res = client.get_profile("14155552671", ignore_profile_pic=True)
    assert res.get("exists") is False


def test_carrier(client: WhatsAppDataClient) -> None:
    res = client.carrier_lookup(NUMBER)
    assert "success" in res


def test_check_cached_cache_only(client: WhatsAppDataClient) -> None:
    res = client.check_cached(NUMBER, mode="cacheOnly")
    assert res["_source"] == "cache"


def test_search_empty(client: WhatsAppDataClient) -> None:
    res = client.search(country_code="ZZ", limit=2)
    assert res["data"]["docs"] == []
