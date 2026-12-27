from urllib.parse import parse_qsl, urlsplit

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


# ── your key ─────────────────────────────────────────────────────────────

def test_get_usage_reads_the_balance():
    client, s = make([{"json": {"status": "active", "requests": {"total": 10, "used": 4, "left": 6}}}])
    assert client.get_usage(days=7)["requests"]["left"] == 6
    assert s.calls[0]["url"] == "https://whatsapp-proxy.checkleaked.cc/usage?days=7"


def test_get_usage_refuses_a_rapidapi_key_before_any_request():
    client, s = make([], transport="rapidapi")
    with pytest.raises(ValidationError):
        client.get_usage()
    assert s.calls == []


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


def _query(url: str) -> dict:
    return dict(parse_qsl(urlsplit(url).query))


def test_search_username_filters():
    client, s = make([{"json": {"success": True, "data": {"docs": []}}}])
    client.search(username="@frog", has_username=True)
    assert _query(s.calls[0]["url"]) == {"username": "@frog", "hasUsername": "true"}

    client2, s2 = make([{"json": {"success": True, "data": {"docs": []}}}])
    client2.search(has_username=False)
    assert _query(s2.calls[0]["url"]) == {"hasUsername": "false"}


def test_username_on_search_rows_and_profile():
    row = {"number": "14155552671", "exists": True, "username": "frogdog_"}
    client, _ = make([{"json": {"success": True, "data": {"docs": [row]}}}, {"json": row}])
    page = client.search(username="frog")
    assert page["data"]["docs"][0]["username"] == "frogdog_"
    assert client.get_profile("14155552671")["username"] == "frogdog_"


# ── facebook leak search ─────────────────────────────────────────────────

FB_PAGE = {
    "success": True,
    "data": {
        "docs": [
            {
                "number": "15551234567",
                "e164": "+15551234567",
                "regionCode": "US",
                "fbId": "100001",
                "firstName": "Jane",
                "lastName": "Doe",
                "gender": "female",
                "other": {"location": "Austin, Texas"},
                "facebookProfile": "https://facebook.com/profile.php?id=100001",
                "whatsapp": {
                    "status": "found",
                    "name": "Jane",
                    "username": "janedoe",
                    "isBusiness": True,
                    "checkedAt": "2026-11-20T10:00:00.000Z",
                    "business": {"name": "Jane Co", "categories": "Bakery, Cafe"},
                },
            },
            {"number": "15557654321", "e164": "+15557654321", "whatsapp": {"status": "notOnWhatsapp"}},
        ],
        "totalDocs": 2,
        "capped": False,
        "page": 1,
        "limit": 25,
        "whatsappAvailable": True,
    },
}


def test_facebook_leak_search_path_and_filters():
    client, s = make([{"json": FB_PAGE}])
    res = client.search_facebook_leak(
        q="jane doe",
        field="name",
        country_code="US",
        gender="female",
        has_email=True,
        page=2,
        limit=50,
    )
    call = s.calls[0]
    assert call["method"] == "GET"
    assert call["url"].split("?")[0] == "https://whatsapp-proxy.checkleaked.cc/facebook-leak/search"
    assert call["headers"]["x-rapidapi-key"] == "test-key"
    assert _query(call["url"]) == {
        "q": "jane doe",
        "field": "name",
        "countryCode": "US",
        "gender": "female",
        "hasEmail": "true",
        "page": "2",
        "limit": "50",
    }
    assert res["data"]["totalDocs"] == 2
    assert res["data"]["whatsappAvailable"] is True
    first = res["data"]["docs"][0]
    assert first["whatsapp"]["status"] == "found"
    assert first["whatsapp"]["username"] == "janedoe"
    assert first["whatsapp"]["business"]["categories"] == "Bakery, Cafe"
    assert res["data"]["docs"][1]["whatsapp"]["status"] == "notOnWhatsapp"


def test_facebook_leak_sends_false_booleans_explicitly():
    client, s = make([{"json": FB_PAGE}])
    client.search_facebook_leak(number="15551234567", whatsapp=False, has_email=False)
    assert _query(s.calls[0]["url"]) == {
        "number": "15551234567",
        "whatsapp": "false",
        "hasEmail": "false",
    }


def test_facebook_leak_no_params_and_no_config_leak():
    client, s = make([{"json": FB_PAGE}])
    client.search_facebook_leak()
    assert s.calls[0]["url"] == "https://whatsapp-proxy.checkleaked.cc/facebook-leak/search"

    client2, s2 = make([{"json": FB_PAGE}])
    client2.search_facebook_leak(q="doe", timeout=5.0, retries=0)
    assert s2.calls[0]["url"] == "https://whatsapp-proxy.checkleaked.cc/facebook-leak/search?q=doe"
    assert s2.calls[0]["timeout"] == 5.0


def test_facebook_leak_400_is_http_error_with_code():
    body = {"success": False, "code": "INVALID_PARAMETER", "error": "limit must be between 1 and 100."}
    client, s = make([{"status": 400, "json": body}])
    with pytest.raises(HttpError) as ei:
        client.search_facebook_leak(limit=500)
    assert ei.value.status == 400
    assert ei.value.body["code"] == "INVALID_PARAMETER"
    assert len(s.calls) == 1  # 4xx is not retried


def test_facebook_leak_rapidapi_403_is_auth_error():
    body = {"success": False, "code": "ENDPOINT_UNAVAILABLE", "error": "direct API key only"}
    client, s = make([{"status": 403, "json": body}], transport="rapidapi")
    with pytest.raises(AuthError) as ei:
        client.search_facebook_leak(q="doe")
    assert ei.value.status == 403
    assert ei.value.body["code"] == "ENDPOINT_UNAVAILABLE"
    assert s.calls[0]["url"].endswith(".p.rapidapi.com/facebook-leak/search?q=doe")


def test_facebook_leak_429_rate_limit_with_retry_after():
    body = {"success": False, "code": "RATE_LIMITED", "error": "slow down"}
    client, _ = make(
        [{"status": 429, "json": body, "headers": {"retry-after": "12"}}], retries=0
    )
    with pytest.raises(RateLimitError) as ei:
        client.search_facebook_leak(q="doe")
    assert ei.value.retry_after_ms == 12000
    assert ei.value.body["code"] == "RATE_LIMITED"


def test_facebook_leak_504_too_broad_never_retried():
    body = {"success": False, "code": "TOO_BROAD", "error": "Too many matches"}
    client, s = make([{"status": 504, "json": body}])
    with pytest.raises(HttpError) as ei:
        client.search_facebook_leak(q="john")
    assert ei.value.status == 504
    assert ei.value.body["code"] == "TOO_BROAD"
    assert len(s.calls) == 1


def test_facebook_leak_503_busy_retried_like_any_5xx_get():
    busy = {"success": False, "code": "BUSY", "error": "busy"}
    client, s = make(
        [{"status": 503, "json": busy, "headers": {"retry-after": "0"}}, {"json": FB_PAGE}],
        retry_delay=0.001,
    )
    res = client.search_facebook_leak(q="doe")
    assert res["success"] is True
    assert len(s.calls) == 2


# ── linkedin on a profile lookup ─────────────────────────────────────────

LI_PROFILE = {
    "linkedinUrl": "https://www.linkedin.com/in/jane-doe",
    "fullName": "Jane Doe",
    "firstName": "Jane",
    "lastName": "Doe",
    "jobTitle": "Engineer",
    "company": "Acme",
    "industry": "Computer Software",
    "country": "UY",
    "location": "Montevideo",
    "skills": None,
    "summary": None,
    "details": {"emails": "jane@acme.test", "phones": "+59899123456"},
}


def test_get_profile_linkedin_flag_sent_as_1():
    client, s = make([{"json": {}}])
    client.get_profile("59898297150", linkedin=True)
    assert _query(s.calls[0]["url"]) == {"linkedin": "1"}


def test_get_profile_linkedin_omitted_unless_true():
    client, s = make([{"json": {}}])
    client.get_profile("59898297150", linkedin=False)
    client.get_profile("59898297150")
    assert s.calls[0]["url"] == "https://whatsapp-proxy.checkleaked.cc/number/59898297150"
    assert s.calls[1]["url"] == "https://whatsapp-proxy.checkleaked.cc/number/59898297150"


def test_get_profile_returns_linkedin_hit_and_miss():
    hit = {"number": "59898297150", "exists": True,
           "linkedin": {"success": True, "profiles": [LI_PROFILE], "count": 1}}
    client, _ = make([{"json": hit}])
    li = client.get_profile("59898297150", linkedin=True)["linkedin"]
    assert li["success"] is True
    assert li["count"] == 1
    assert li["profiles"][0]["fullName"] == "Jane Doe"

    miss = {"number": "59898297150", "exists": True,
            "linkedin": {"error": "No LinkedIn profile for this number", "success": None}}
    client2, _ = make([{"json": miss}])
    li2 = client2.get_profile("59898297150", linkedin=True)["linkedin"]
    assert li2["success"] is None
    assert li2["error"] == "No LinkedIn profile for this number"


# ── linkedin search ──────────────────────────────────────────────────────

LI_PAGE = {
    "success": True,
    "data": {
        "docs": [
            {
                **LI_PROFILE,
                "id": 4711,
                "whatsapp": {
                    "checked": True,
                    "onWhatsapp": True,
                    "numbers": [
                        {
                            "number": "+59899123456",
                            "status": "found",
                            "summary": {"status": "found", "name": "Jane", "username": "janedoe"},
                        },
                        {"number": "+59899000000", "status": "absent"},
                    ],
                },
            },
            {**LI_PROFILE, "id": 4712, "fullName": "John Roe"},
        ],
        "totalDocs": 2,
        "capped": False,
        "nextCursor": 4712,
        "limit": 25,
        "whatsappAvailable": True,
        "indexComplete": True,
    },
}


def test_search_linkedin_path_and_whatsapp_false():
    client, s = make([{"json": LI_PAGE}])
    client.search_linkedin(country="UY", job_role="engineering", whatsapp=False)
    call = s.calls[0]
    assert call["method"] == "GET"
    assert call["url"].split("?")[0] == "https://whatsapp-proxy.checkleaked.cc/linkedin/search"
    assert call["headers"]["x-rapidapi-key"] == "test-key"
    assert _query(call["url"]) == {"country": "UY", "jobRole": "engineering", "whatsapp": "false"}


def test_search_linkedin_sends_every_filter_and_repeats_has():
    client, s = make([{"json": LI_PAGE}])
    client.search_linkedin(
        q="data engineer",
        number="+59899123456",
        country="UY",
        industry="Computer Software",
        job_role="engineering",
        company_size="51-200",
        salary="100k-150k",
        company="Acme",
        has=["phones", "emails"],
        cursor=4712,
        limit=50,
        whatsapp=True,
    )
    pairs = parse_qsl(urlsplit(s.calls[0]["url"]).query)
    assert pairs == [
        ("q", "data engineer"),
        ("number", "+59899123456"),
        ("country", "UY"),
        ("industry", "Computer Software"),
        ("jobRole", "engineering"),
        ("companySize", "51-200"),
        ("salary", "100k-150k"),
        ("company", "Acme"),
        ("has", "phones"),
        ("has", "emails"),
        ("cursor", "4712"),
        ("limit", "50"),
        ("whatsapp", "true"),
    ]


def test_search_linkedin_has_is_repeated_keys_in_the_exact_url():
    client, s = make([{"json": LI_PAGE}])
    client.search_linkedin(country="UY", has=["phones", "emails"])
    assert s.calls[0]["url"] == (
        "https://whatsapp-proxy.checkleaked.cc/linkedin/search"
        "?country=UY&has=phones&has=emails"
    )


def test_search_linkedin_has_accepts_tuple_and_single_string():
    client, s = make([{"json": LI_PAGE}])
    client.search_linkedin(has=("emails",))
    client.search_linkedin(has="phones")  # type: ignore[arg-type]
    assert s.calls[0]["url"].endswith("/linkedin/search?has=emails")
    assert s.calls[1]["url"].endswith("/linkedin/search?has=phones")


def test_search_linkedin_no_params_empty_has_and_no_config_leak():
    client, s = make([{"json": LI_PAGE}])
    client.search_linkedin()
    assert s.calls[0]["url"] == "https://whatsapp-proxy.checkleaked.cc/linkedin/search"

    client2, s2 = make([{"json": LI_PAGE}])
    client2.search_linkedin(q="doe", has=[], timeout=5.0, retries=0)
    assert s2.calls[0]["url"] == "https://whatsapp-proxy.checkleaked.cc/linkedin/search?q=doe"
    assert s2.calls[0]["timeout"] == 5.0


def test_search_linkedin_encodes_values():
    client, s = make([{"json": LI_PAGE}])
    client.search_linkedin(q="c++ & rust", company="A&B Ltd")
    assert _query(s.calls[0]["url"]) == {"q": "c++ & rust", "company": "A&B Ltd"}


def test_search_linkedin_returns_typed_page_with_cursor():
    client, _ = make([{"json": LI_PAGE}])
    res = client.search_linkedin(q="engineer")
    data = res["data"]
    assert data["totalDocs"] == 2
    assert data["nextCursor"] == 4712
    assert data["indexComplete"] is True
    first = data["docs"][0]
    assert first["id"] == 4711
    assert first["fullName"] == "Jane Doe"
    assert first["whatsapp"]["onWhatsapp"] is True
    nums = first["whatsapp"]["numbers"]
    assert nums[0]["status"] == "found" and nums[0]["summary"]["username"] == "janedoe"
    assert nums[1]["status"] == "absent" and "summary" not in nums[1]
    assert "whatsapp" not in data["docs"][1]


def test_search_linkedin_cursor_paging_stops_on_null():
    last = {"success": True, "data": {**LI_PAGE["data"], "nextCursor": None}}
    client, s = make([{"json": LI_PAGE}, {"json": last}])
    cursor = None
    pages = 0
    while True:
        page = client.search_linkedin(q="engineer", cursor=cursor)
        pages += 1
        cursor = page["data"]["nextCursor"]
        if cursor is None:
            break
    assert pages == 2
    assert _query(s.calls[0]["url"]) == {"q": "engineer"}
    assert _query(s.calls[1]["url"]) == {"q": "engineer", "cursor": "4712"}


def test_search_linkedin_400_phone_like_q_is_http_error_with_code():
    body = {"success": False, "code": "INVALID_QUERY", "error": "Use number for phone numbers."}
    client, s = make([{"status": 400, "json": body}])
    with pytest.raises(HttpError) as ei:
        client.search_linkedin(q="59899123456")
    assert ei.value.status == 400
    assert ei.value.body["code"] == "INVALID_QUERY"
    assert len(s.calls) == 1  # 4xx is not retried


def test_search_linkedin_rapidapi_403_is_auth_error():
    body = {"success": False, "code": "ENDPOINT_UNAVAILABLE", "error": "direct API key only"}
    client, s = make([{"status": 403, "json": body}], transport="rapidapi")
    with pytest.raises(AuthError) as ei:
        client.search_linkedin(q="doe")
    assert ei.value.status == 403
    assert ei.value.body["code"] == "ENDPOINT_UNAVAILABLE"
    assert s.calls[0]["url"].endswith(".p.rapidapi.com/linkedin/search?q=doe")


def test_search_linkedin_429_rate_limit_with_retry_after():
    body = {"success": False, "code": "RATE_LIMITED", "error": "slow down"}
    client, _ = make(
        [{"status": 429, "json": body, "headers": {"retry-after": "12"}}], retries=0
    )
    with pytest.raises(RateLimitError) as ei:
        client.search_linkedin(q="doe")
    assert ei.value.retry_after_ms == 12000
    assert ei.value.body["code"] == "RATE_LIMITED"


def test_search_linkedin_504_too_broad_never_retried():
    body = {"success": False, "code": "TOO_BROAD", "error": "Too many matches"}
    client, s = make([{"status": 504, "json": body}])
    with pytest.raises(HttpError) as ei:
        client.search_linkedin(q="engineer")
    assert ei.value.status == 504
    assert ei.value.body["code"] == "TOO_BROAD"
    assert len(s.calls) == 1


def test_search_linkedin_503_retried_like_any_5xx_get():
    busy = {"success": False, "code": "BUSY", "error": "busy"}
    client, s = make([{"status": 503, "json": busy}, {"json": LI_PAGE}], retry_delay=0.001)
    res = client.search_linkedin(q="doe")
    assert res["success"] is True
    assert len(s.calls) == 2


# ── build_query lists ────────────────────────────────────────────────────

def test_build_query_repeats_key_per_list_item_and_skips_empty_lists():
    from whatsapp_data_sdk.utils import build_query

    assert build_query({"has": ["phones", "emails"], "a": "1"}) == "?has=phones&has=emails&a=1"
    assert build_query({"has": ["a b", "c&d"]}) == "?has=a+b&has=c%26d"
    assert build_query({"has": []}) == ""
    assert build_query({"has": [], "limit": 5, "flag": True, "off": False}) == "?limit=5&flag=1"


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
    assert s2.calls[0]["url"] == "https://whatsapp-number-validator18.p.rapidapi.com/number/59898297150"
    assert s2.calls[0]["headers"]["x-rapidapi-host"] == "whatsapp-number-validator18.p.rapidapi.com"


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


# ── retry policy ─────────────────────────────────────────────────────────

@pytest.fixture
def sleeps(monkeypatch):
    """Records each retry wait instead of sleeping."""
    waited = []
    monkeypatch.setattr("whatsapp_data_sdk.http.time.sleep", waited.append)
    return waited


OK = {"number": "59898297150", "exists": True}


def test_504_too_broad_not_retried_but_other_504_is(sleeps):
    too_broad = {"success": False, "code": "TOO_BROAD", "error": "Too many matches"}
    client, s = make([{"status": 504, "json": too_broad}, {"json": OK}])
    with pytest.raises(HttpError) as ei:
        client.get_profile("59898297150")
    assert ei.value.body["code"] == "TOO_BROAD"
    assert len(s.calls) == 1 and sleeps == []

    client, s = make([{"status": 504, "json": {"error": "gateway timeout"}}, {"json": OK}], retry_delay=0.25)
    assert client.get_profile("59898297150")["exists"] is True
    assert len(s.calls) == 2 and sleeps == [0.25]


def test_503_waits_retry_after_instead_of_backoff(sleeps):
    busy = {"success": False, "code": "BUSY", "error": "busy"}
    client, s = make([{"status": 503, "json": busy, "headers": {"retry-after": "5"}}, {"json": OK}], retry_delay=0.01)
    assert client.get_profile("59898297150")["exists"] is True
    assert len(s.calls) == 2 and sleeps == [5.0]


def test_429_waits_retry_after_even_when_shorter_than_backoff(sleeps):
    client, s = make(
        [{"status": 429, "json": {"error": "slow"}, "headers": {"retry-after": "1"}}, {"json": OK}], retry_delay=10
    )
    assert client.get_profile("59898297150")["exists"] is True
    assert len(s.calls) == 2 and sleeps == [1.0]


def test_long_retry_after_is_capped_at_30_seconds(sleeps):
    client, s = make([{"status": 503, "json": {"code": "BUSY"}, "headers": {"retry-after": "120"}}, {"json": OK}])
    assert client.get_profile("59898297150")["exists"] is True
    assert sleeps == [30.0]


def test_backoff_without_retry_after(sleeps):
    client, s = make([{"status": 503, "json": {"code": "BUSY"}}], retries=2, retry_delay=0.2)
    with pytest.raises(HttpError):
        client.get_profile("59898297150")
    assert len(s.calls) == 3 and sleeps == [0.2, 0.4]


def test_retries_still_bound_retry_after_and_503_exposes_it(sleeps):
    busy = {"success": False, "code": "BUSY", "error": "busy"}
    client, s = make([{"status": 503, "json": busy, "headers": {"retry-after": "2"}}], retries=1)
    with pytest.raises(HttpError) as ei:
        client.get_profile("59898297150")
    assert not isinstance(ei.value, RateLimitError)
    assert ei.value.retry_after_ms == 2000
    assert len(s.calls) == 2 and sleeps == [2.0]
