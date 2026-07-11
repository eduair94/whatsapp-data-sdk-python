import pytest
import requests

from whatsapp_data_sdk import (
    AuthError,
    HttpError,
    RateLimitError,
    TimeoutError,
    ValidationError,
    WhatsAppDataClient,
)

from .helpers import FakeSession, make


# ── profile ──────────────────────────────────────────────────────────────

def test_get_profile_strips_non_digits_and_sends_key():
    client, s = make([{"json": {"number": "59898297150", "exists": True}}])
    res = client.get_profile("+598 98 297 150")
    assert res["exists"] is True
    assert s.calls[0]["url"] == "https://whatsapp-proxy.checkleaked.cc/number/59898297150"
    assert s.calls[0]["headers"]["x-rapidapi-key"] == "test-key"


def test_get_profile_encodes_bool_flags_as_1():
    client, s = make([{"json": {}}])
    client.get_profile("59898297150", telegram=True, google=True, base64=False)
    url = s.calls[0]["url"]
    assert "telegram=1" in url and "google=1" in url and "base64" not in url


def test_not_found_returns_body_not_raise():
    nf = {"number": "14155552671", "exists": False, "code": "NUMBER_NOT_FOUND"}
    client, _ = make([{"status": 404, "json": nf}])
    res = client.get_profile("14155552671")
    assert res["exists"] is False
    assert res["code"] == "NUMBER_NOT_FOUND"


def test_invalid_number_400_raises():
    client, _ = make([{"status": 400, "json": {"error": "Invalid phone number"}}])
    with pytest.raises(HttpError):
        client.get_profile("15550001234")


def test_no_picture_path():
    client, s = make([{"json": {}}])
    client.get_profile_no_picture("59898297150")
    assert "/number/no_picture/59898297150" in s.calls[0]["url"]


def test_get_last_picture_bytes_and_data_uri():
    client, _ = make([{"bytes": b"\x01\x02\x03\x04", "content_type": "image/jpeg"}])
    pic = client.get_last_picture("59898297150")
    assert pic.content == b"\x01\x02\x03\x04"
    assert pic.to_data_uri() == "data:image/jpeg;base64,AQIDBA=="


# ── carrier / bulk / telegram ────────────────────────────────────────────

def test_carrier_endpoints():
    client, s = make([{"json": {"success": True}}])
    client.carrier_lookup("59898297150")
    assert "/carrier/59898297150" in s.calls[0]["url"]
    client2, s2 = make([{"json": {"success": True}}])
    client2.carrier_lookup_alt("59898297150", page=2)
    assert "/phone_data/59898297150" in s2.calls[0]["url"]
    assert "page=2" in s2.calls[0]["url"]


def test_bulk_check_digits_and_cap():
    client, s = make([{"json": []}])
    client.bulk_check(["+1 415 555 2671", "59898297150"])
    assert s.calls[0]["method"] == "POST"
    assert s.calls[0]["body"]["numbers"] == ["14155552671", "59898297150"]
    client2, _ = make([{"json": []}])
    with pytest.raises(ValidationError):
        client2.bulk_check([str(i) for i in range(51)])


def test_bulk_db_full_e164_and_fullinfo():
    client, s = make([{"json": {"success": True, "data": {}}}])
    client.bulk_check_db_full(["972526658013"])
    assert "/phone-numbers/bulk-check/full" in s.calls[0]["url"]
    assert s.calls[0]["body"] == {"numbers": ["+972526658013"], "fullInfo": True}


def test_telegram_join_and_snake_case():
    data = {"success": True, "data": {"+59898297150": {"first_name": "Edu", "premium": True}}}
    client, s = make([{"json": data}])
    res = client.get_telegram_profile(["59898297150", "+1 415 555 2671"])
    assert "phones=59898297150%2C14155552671" in s.calls[0]["url"] or "phones=59898297150,14155552671" in s.calls[0]["url"]
    entry = res["data"]["+59898297150"]
    assert entry["first_name"] == "Edu" and entry["premium"] is True


# ── search ───────────────────────────────────────────────────────────────

def test_search_requires_coords_for_maps():
    client, _ = make([{"json": {}}])
    with pytest.raises(ValidationError):
        client.search_google_maps(latitude=None, longitude=None)  # type: ignore[arg-type]


def test_search_empty_404_returns():
    empty = {"success": False, "error": "No results", "data": {"docs": []}}
    client, _ = make([{"status": 404, "json": empty}])
    res = client.search(country_code="ZZ")
    assert res["success"] is False
    assert res["data"]["docs"] == []


def test_search_sends_false_booleans_and_no_config_leak():
    client, s = make([{"json": {"success": True, "data": {"docs": []}}}])
    client.search(is_business=False, has_profile_pic=True, timeout=5.0, retries=1)
    url = s.calls[0]["url"]
    assert "isBusiness=false" in url and "hasProfilePic=true" in url
    assert "timeout" not in url and "retries" not in url


# ── checkCached ──────────────────────────────────────────────────────────

def test_check_cached_hit():
    client, s = make([{"json": {"number": "59898297150", "exists": True}}])
    res = client.check_cached("59898297150")
    assert res["_source"] == "cache"
    assert len(s.calls) == 1
    assert "/number_cache/59898297150" in s.calls[0]["url"]


def test_check_cached_authoritative_negative_is_hit():
    neg = {"number": "14155552671", "exists": False, "code": "NUMBER_NOT_FOUND"}
    client, s = make([{"status": 404, "json": neg}])
    res = client.check_cached("14155552671")
    assert res["_source"] == "cache"
    assert res["exists"] is False
    assert len(s.calls) == 1  # no live fallback


def test_check_cached_true_miss_falls_back_to_live():
    client, s = make([
        {"status": 404, "json": {"code": "NOT_IN_DATABASE"}},
        {"json": {"number": "59898297150", "exists": True}},
    ])
    res = client.check_cached("59898297150")
    assert res["_source"] == "live"
    assert len(s.calls) == 2
    assert "/number_cache/" in s.calls[0]["url"]
    assert "/number/59898297150" in s.calls[1]["url"]


def test_check_cached_cache_only_no_live():
    client, s = make([{"status": 404, "json": {"code": "NOT_IN_DATABASE"}}])
    res = client.check_cached("59898297150", mode="cacheOnly")
    assert res["_source"] == "cache"
    assert res["exists"] is False
    assert res["number"] == "59898297150"
    assert len(s.calls) == 1


# ── transport routing ────────────────────────────────────────────────────

def test_rapidapi_routes_cache_and_live():
    client, s = make([{"json": {"number": "1", "exists": True}}], transport="rapidapi")
    client.check_cached("59898297150")
    assert s.calls[0]["url"] == "https://wp-data-db-only.p.rapidapi.com/number_cache/59898297150"
    assert s.calls[0]["headers"]["x-rapidapi-host"] == "wp-data-db-only.p.rapidapi.com"

    client2, s2 = make([{"json": {}}], transport="rapidapi")
    client2.get_profile("59898297150")
    assert s2.calls[0]["url"] == "https://wp-data.p.rapidapi.com/number/59898297150"
    assert s2.calls[0]["headers"]["x-rapidapi-host"] == "wp-data.p.rapidapi.com"


# ── errors / retries ─────────────────────────────────────────────────────

def test_403_maps_to_auth_error():
    client, _ = make([{"status": 403, "json": {"message": "not subscribed"}}])
    with pytest.raises(AuthError):
        client.get_profile("59898297150")


def test_429_maps_to_rate_limit_with_retry_after():
    client, _ = make(
        [{"status": 429, "json": {"error": "slow"}, "headers": {"retry-after": "2"}}],
        retries=0,
    )
    with pytest.raises(RateLimitError) as ei:
        client.carrier_lookup("59898297150")
    assert ei.value.retry_after_ms == 2000


def test_get_retries_5xx_then_succeeds():
    client, s = make(
        [{"status": 500, "json": {"error": "boom"}}, {"json": {"exists": True}}],
        retry_delay=0.001,
    )
    res = client.get_profile("59898297150")
    assert res["exists"] is True
    assert len(s.calls) == 2


def test_post_not_retried_on_5xx():
    client, s = make([{"status": 500, "json": {"error": "boom"}}], retry_delay=0.001)
    with pytest.raises(HttpError):
        client.bulk_check(["59898297150"])
    assert len(s.calls) == 1  # no double-spend


def test_timeout_maps_to_timeout_error():
    class TimeoutSession:
        calls: list = []

        def request(self, *a, **k):
            raise requests.exceptions.Timeout("timed out")

    client = WhatsAppDataClient("k", session=TimeoutSession(), retries=0)
    with pytest.raises(TimeoutError):
        client.get_profile("59898297150")
