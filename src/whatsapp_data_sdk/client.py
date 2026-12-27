"""The WhatsApp Data API client."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

from .config import ResolvedConfig, resolve_config
from .errors import ValidationError
from .http import HttpTransport
from .key_usage import KeyUsage
from .types import (
    BulkDbResponse,
    CarrierAltResponse,
    CarrierLookupResponse,
    DeviceCountResponse,
    DriveFolderInfoResponse,
    FacebookLeakSearchResponse,
    LinkedInSearchResponse,
    OsintInfoResponse,
    PaginatedResponse,
    PhoneBreachesResponse,
    PictureResult,
    ProximitySearchResponse,
    TelegramCheckResponse,
    WhatsAppEntry,
)
from .utils import QueryValue, to_digits, to_e164

_NOT_IN_DATABASE = re.compile(r"NOT_?IN_?DATABASE", re.IGNORECASE)


class WhatsAppDataClient:
    """Client for the WhatsApp Data API.

    >>> client = WhatsAppDataClient(api_key="...")
    >>> profile = client.get_profile("59898297150")

    The default ``proxy`` transport talks to ``whatsapp-proxy.checkleaked.cc``.
    Pass ``transport="rapidapi"`` to use the RapidAPI hosts instead
    (``whatsapp-number-validator18`` live, ``wp-data-db-only`` cache). Every method also accepts ``timeout`` and
    ``retries`` for per-call tuning.
    """

    def __init__(
        self,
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
    ) -> None:
        self.config: ResolvedConfig = resolve_config(
            api_key,
            transport=transport,
            base_url=base_url,
            cache_base_url=cache_base_url,
            rapidapi_host=rapidapi_host,
            rapidapi_cache_host=rapidapi_cache_host,
            timeout=timeout,
            retries=retries,
            retry_delay=retry_delay,
            user_agent=user_agent,
            session=session,
        )
        self.http = HttpTransport(self.config)

    # ── Your key ────────────────────────────────────────────────────────

    def get_usage(
        self,
        *,
        days: Optional[int] = None,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> KeyUsage:
        """Balance and usage of your key: requests left, when it ends, how long
        the balance lasts and the use per day and endpoint. ``GET /usage``

        Free: it takes nothing from the balance, and it also answers for a key
        that ended or is used up. ``days`` is 7, 30 (default) or 90. Direct
        keys only: a RapidAPI key has its usage on the RapidAPI dashboard.
        """
        if self.config.transport == "rapidapi":
            raise ValidationError(
                "get_usage() needs a direct API key; a RapidAPI key has its usage on the RapidAPI dashboard"
            )
        return self.http.request(
            self.config.live, "/usage", query={"days": days}, timeout=timeout, retries=retries
        ).data

    # ── Profile ─────────────────────────────────────────────────────────

    def get_profile(
        self,
        number: str,
        *,
        telegram: Optional[bool] = None,
        base64: Optional[bool] = None,
        lookup: Optional[bool] = None,
        google: Optional[bool] = None,
        linkedin: Optional[bool] = None,
        include_carrier: Optional[bool] = None,
        ignore_profile_pic: Optional[bool] = None,
        include_updated_picture_history: Optional[bool] = None,
        gemini_face_analysis: Optional[bool] = None,
        reverse_image_search: Optional[bool] = None,
        full_ai_report: Optional[bool] = None,
        include_device_count: Optional[bool] = None,
        only_check: Optional[bool] = None,
        force_bypass_cache: Optional[bool] = None,
        bypass_profile_pic_cache: Optional[bool] = None,
        use_cache: Optional[bool] = None,
        include_leak_check_pro: Optional[bool] = None,
        check_leaked_api_key: Optional[str] = None,
        ip: Optional[str] = None,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> WhatsAppEntry:
        """Full WhatsApp lookup, with optional enrichments.

        A number that isn't on WhatsApp resolves with ``exists=False`` (and
        ``code="NUMBER_NOT_FOUND"``) — it does NOT raise. An invalid number
        (400), auth failure (401/403), or server error (5xx) raises.

        ``linkedin=True`` adds the LinkedIn profiles (at most 3) whose phone
        matches the number, under ``entry["linkedin"]``:
        ``{"success": True, "profiles": [...], "count": n}``, or
        ``{"error": "...", "success": None}`` on a miss or while the index is
        unavailable (the lookup itself never fails because of it). Returned by
        the direct API (the default ``proxy`` transport) and by the RapidAPI
        "Number Validator" (since 2026-11-26) and "WP Data DB Only" listings.
        """
        query: Dict[str, QueryValue] = {
            "telegram": telegram,
            "base64": base64,
            "lookup": lookup,
            "google": google,
            "linkedin": linkedin,
            "includeCarrier": include_carrier,
            "ignoreProfilePic": ignore_profile_pic,
            "includeUpdatedPictureHistory": include_updated_picture_history,
            "geminiFaceAnalysis": gemini_face_analysis,
            "reverseImageSearch": reverse_image_search,
            "fullAiReport": full_ai_report,
            "includeDeviceCount": include_device_count,
            "onlyCheck": only_check,
            "forceBypassCache": force_bypass_cache,
            "bypassProfilePicCache": bypass_profile_pic_cache,
            "useCache": use_cache,
            "includeLeakCheckPro": include_leak_check_pro,
            "checkLeakedApiKey": check_leaked_api_key,
            "ip": ip,
        }
        return self.http.request(
            self.config.live,
            f"/number/{to_digits(number)}",
            query=query,
            allow404=True,
            timeout=timeout,
            retries=retries,
        ).data

    def get_profile_no_picture(
        self,
        number: str,
        *,
        telegram: Optional[bool] = None,
        lookup: Optional[bool] = None,
        google: Optional[bool] = None,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> WhatsAppEntry:
        """Like :meth:`get_profile` but skips profile-picture processing."""
        return self.http.request(
            self.config.live,
            f"/number/no_picture/{to_digits(number)}",
            query={"telegram": telegram, "lookup": lookup, "google": google},
            allow404=True,
            timeout=timeout,
            retries=retries,
        ).data

    def get_last_picture(
        self,
        number: str,
        *,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> PictureResult:
        """The last stored profile picture as raw JPEG bytes.

        Raises :class:`HttpError` with ``status=404`` when there is no picture.
        """
        res = self.http.request(
            self.config.live,
            f"/picture/{to_digits(number)}",
            accept="bytes",
            timeout=timeout,
            retries=retries,
        )
        return PictureResult(
            content=res.content, content_type=res.content_type or "image/jpeg"
        )

    def get_device_count(
        self,
        number: str,
        *,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> DeviceCountResponse:
        """Number of devices linked to the account, plus history."""
        return self.http.request(
            self.config.live,
            f"/device_count/{to_digits(number)}",
            allow404=True,
            timeout=timeout,
            retries=retries,
        ).data

    def get_osint_info(
        self,
        number: str,
        *,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> OsintInfoResponse:
        """Device/business OSINT summary for a number."""
        return self.http.request(
            self.config.live,
            f"/osint/info/{to_digits(number)}",
            allow404=True,
            timeout=timeout,
            retries=retries,
        ).data

    # ── Breaches ────────────────────────────────────────────────────────

    def get_phone_breaches(
        self,
        number: str,
        *,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> PhoneBreachesResponse:
        """Data-breach lookup via the built-in LeakCheck Pro integration."""
        return self.http.request(
            self.config.live,
            f"/leakcheck/{to_digits(number)}",
            query={"limit": limit, "offset": offset},
            timeout=timeout,
            retries=retries,
        ).data

    def get_phone_breaches_external(
        self,
        number: str,
        api_key: str,
        *,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Data-breach lookup via the legacy checkleaked.cc service using your
        own external API key."""
        if not api_key or not api_key.strip():
            raise ValidationError("api_key is required for get_phone_breaches_external")
        return self.http.request(
            self.config.live,
            f"/check_leaks/{to_digits(number)}",
            query={"apiKey": api_key},
            timeout=timeout,
            retries=retries,
        ).data

    # ── Search & Database ───────────────────────────────────────────────

    def search(
        self,
        *,
        page: Optional[int] = None,
        limit: Optional[int] = None,
        number: Optional[str] = None,
        search: Optional[str] = None,
        country_code: Optional[str] = None,
        sort_by: Optional[str] = None,
        sort_order: Optional[str] = None,
        has_profile_pic: Optional[bool] = None,
        is_business: Optional[bool] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        include_count: Optional[bool] = None,
        has_face_analysis: Optional[bool] = None,
        face_gender: Optional[str] = None,
        face_min_age: Optional[int] = None,
        face_max_age: Optional[int] = None,
        face_people_min: Optional[int] = None,
        face_people_max: Optional[int] = None,
        username: Optional[str] = None,
        has_username: Optional[bool] = None,
        extra: Optional[Mapping[str, QueryValue]] = None,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> PaginatedResponse:
        """Advanced database search. Zero matches resolve to an empty page
        (``success=False``, ``data.docs=[]``) rather than raising.

        ``username`` filters by WhatsApp username: the whole handle or its
        leading part (``"frog"`` matches ``Frogdog_``), case-insensitive, a
        leading ``@`` ignored; it matches only the dedicated username, never a
        display name. ``has_username=True`` keeps only numbers that have a
        username (``False``: only numbers without one); the API ignores it when
        ``username`` is given. Most records have no username.
        """
        query: Dict[str, QueryValue] = {
            "page": page,
            "limit": limit,
            "number": number,
            "search": search,
            "countryCode": country_code,
            "sortBy": sort_by,
            "sortOrder": sort_order,
            "dateFrom": date_from,
            "dateTo": date_to,
            "faceGender": face_gender,
            "faceMinAge": face_min_age,
            "faceMaxAge": face_max_age,
            "facePeopleMin": face_people_min,
            "facePeopleMax": face_people_max,
            "username": username,
            # filter booleans are serialized explicitly ("true"/"false") so a
            # `False` filter is actually sent instead of being dropped:
            "hasUsername": _tri(has_username),
            "hasProfilePic": _tri(has_profile_pic),
            "isBusiness": _tri(is_business),
            "includeCount": _tri(include_count),
            "hasFaceAnalysis": _tri(has_face_analysis),
        }
        if extra:
            query.update(extra)
        return self.http.request(
            self.config.live,
            "/phone-numbers/search",
            query=query,
            allow404=True,
            timeout=timeout,
            retries=retries,
        ).data

    def search_google_maps(
        self,
        *,
        latitude: float,
        longitude: float,
        radius: Optional[int] = None,
        page: Optional[int] = None,
        limit: Optional[int] = None,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> ProximitySearchResponse:
        """Find WhatsApp business numbers within a geographic radius."""
        if not isinstance(latitude, (int, float)) or not isinstance(
            longitude, (int, float)
        ):
            raise ValidationError(
                "search_google_maps requires numeric latitude and longitude"
            )
        return self.http.request(
            self.config.live,
            "/phone-numbers/proximity/search",
            query={
                "latitude": latitude,
                "longitude": longitude,
                "radius": radius,
                "page": page,
                "limit": limit,
            },
            timeout=timeout,
            retries=retries,
        ).data

    def search_facebook_leak(
        self,
        *,
        q: Optional[str] = None,
        field: Optional[str] = None,
        number: Optional[str] = None,
        country_code: Optional[str] = None,
        gender: Optional[str] = None,
        has_email: Optional[bool] = None,
        whatsapp: Optional[bool] = None,
        page: Optional[int] = None,
        limit: Optional[int] = None,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> FacebookLeakSearchResponse:
        """Search the 2019 Facebook leak by name, email, location, workplace or
        phone number. ``GET /facebook-leak/search``

        - ``q``: free text, up to 200 characters and 8 words; every word is
          matched literally, a trailing ``*`` matches a prefix of 3+
          characters. A value that is only a phone number is treated as
          ``number``. Omit it to browse what the filters allow, in
          phone-number order.
        - ``field``: ``"name"`` | ``"email"`` | ``"location"`` | ``"work"`` —
          match ``q`` against one column group only.
        - ``number``: exact lookup with country code (8-15 digits); takes
          precedence over ``q``.
        - ``country_code`` (ISO 3166-1 alpha-2), ``gender`` (``"male"`` |
          ``"female"``), ``has_email`` (only records with an email).
        - ``whatsapp``: cross each row with the WhatsApp cache (API default
          ``True``; cache-only, never a live lookup). ``False`` skips it.
        - ``page`` (>= 1) and ``limit`` (1-100, default 25);
          ``page * limit`` may not exceed 10,000.

        One credit per successful page. Out-of-range values are refused with a
        400, not clamped.

        **Direct API keys only** (the default ``proxy`` transport). It is not
        available on RapidAPI: on the ``rapidapi`` transport the API answers
        403 (``ENDPOINT_UNAVAILABLE``), raised as :class:`AuthError`.

        Errors carry the API's ``code`` in ``err.body["code"]``: 400
        :class:`HttpError` (``INVALID_PARAMETER``, ``INVALID_NUMBER``,
        ``INVALID_QUERY``); 429 :class:`RateLimitError` (``RATE_LIMITED``,
        30/min and 2,000/day per key, ``retry_after_ms`` from Retry-After);
        502 ``UPSTREAM_ERROR``, 503 ``BUSY`` and 504 ``TOO_BROAD`` (add words,
        a ``field`` or ``country_code``) as :class:`HttpError`. 502 and 503 are
        retried per ``retries`` (a 503 after its Retry-After, at most 30 s);
        504 ``TOO_BROAD`` is never retried.
        """
        return self.http.request(
            self.config.live,
            "/facebook-leak/search",
            query={
                "q": q,
                "field": field,
                "number": number,
                "countryCode": country_code,
                "gender": gender,
                # sent explicitly ("true"/"false"): whatsapp defaults to true
                # on the API, so a False must reach it.
                "hasEmail": _tri(has_email),
                "whatsapp": _tri(whatsapp),
                "page": page,
                "limit": limit,
            },
            timeout=timeout,
            retries=retries,
        ).data

    def search_linkedin(
        self,
        *,
        q: Optional[str] = None,
        number: Optional[str] = None,
        country: Optional[str] = None,
        industry: Optional[str] = None,
        job_role: Optional[str] = None,
        company_size: Optional[str] = None,
        salary: Optional[str] = None,
        company: Optional[str] = None,
        has: Optional[List[str]] = None,
        cursor: Optional[int] = None,
        limit: Optional[int] = None,
        whatsapp: Optional[bool] = None,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> LinkedInSearchResponse:
        """Search the LinkedIn profile dataset by words, filters or phone
        number. ``GET /linkedin/search``

        Each profile carries ``details`` (emails, phones and other source
        columns) and, when it has a valid phone number, a ``whatsapp``
        cross-reference: per number, the WhatsApp cache's record (profile,
        username, business details), ``status="notOnWhatsapp"`` or
        ``status="absent"`` — a cache read only, never a live lookup — unless
        ``whatsapp=False``.

        - ``q``: free text, up to 200 characters and 8 words (a name, job
          title, skill…); every word is matched literally (operators and
          ``field:value`` terms have no effect). A word with 7+ digits in a
          row, or made only of digits and phone punctuation with 7+ digits in
          all, is refused with a 400: look phone numbers up with ``number``.
          Omit it to browse by filters.
        - ``number``: phone lookup with country code (8-15 digits, digits and
          a leading ``+`` only); returns the profiles that list the number (at
          most 10, no paging). Takes precedence over ``q`` and the filters.
        - ``country`` (ISO 3166-1 alpha-2), ``industry``, ``job_role``,
          ``company_size``, ``salary`` and ``company``: filters, combined with
          AND. ``industry``, ``company_size`` and ``salary`` take the
          dataset's own spelling (e.g. ``"Computer Software"``, ``"51-200"``).
        - ``has``: only profiles that have this kind of contact data
          (``"phones"`` and/or ``"emails"``); sent as repeated keys
          (``has=phones&has=emails``), several values combined with AND.
        - ``cursor``: pass the previous page's ``data["nextCursor"]`` (``None``
          on the last page); omit it for the first page.
        - ``limit`` (1-100, default 25; at most 10 with ``number``).
        - ``whatsapp``: cross each profile's numbers with the WhatsApp cache
          (API default ``True``). ``False`` skips it.

        Out-of-range values are refused with a 400, not clamped.

        **Direct API keys only** (the default ``proxy`` transport). It is not
        available on RapidAPI: on the ``rapidapi`` transport the API answers
        403 (``ENDPOINT_UNAVAILABLE``), raised as :class:`AuthError`.

        Errors carry the API's ``code`` in ``err.body["code"]``: 400
        :class:`HttpError` (``INVALID_PARAMETER``, ``INVALID_NUMBER``,
        ``INVALID_QUERY``); 429 :class:`RateLimitError` (``RATE_LIMITED``,
        30/min and 2,000/day per key, ``retry_after_ms`` from Retry-After);
        502 ``UPSTREAM_ERROR``, 503 ``BUSY``/``UNAVAILABLE`` and 504
        ``TOO_BROAD`` (add words or filters) as :class:`HttpError`. 502 and 503
        are retried per ``retries`` (a 503 after its Retry-After, at most
        30 s); 504 ``TOO_BROAD`` is never retried.
        """
        return self.http.request(
            self.config.live,
            "/linkedin/search",
            query={
                "q": q,
                "number": number,
                "country": country,
                "industry": industry,
                "jobRole": job_role,
                "companySize": company_size,
                "salary": salary,
                "company": company,
                # repeated keys: has=phones&has=emails
                "has": has,
                "cursor": cursor,
                "limit": limit,
                # sent explicitly ("true"/"false"): whatsapp defaults to true
                # on the API, so a False must reach it.
                "whatsapp": _tri(whatsapp),
            },
            timeout=timeout,
            retries=retries,
        ).data

    def get_leaked_numbers_info(
        self,
        *,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> DriveFolderInfoResponse:
        """Access to the full leaked-numbers dataset (Google Drive link).

        **MEGA tier only** — lower tiers receive a 403 (:class:`AuthError`).
        """
        return self.http.request(
            self.config.live, "/leaks/info", timeout=timeout, retries=retries
        ).data

    # ── Bulk ────────────────────────────────────────────────────────────

    def bulk_check(
        self,
        numbers: Sequence[str],
        *,
        include_business: Optional[bool] = None,
        no_ban_status: Optional[bool] = None,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Live WhatsApp verification of many numbers at once (max 50)."""
        listed = _normalize_list(numbers, to_digits, 50)
        return self.http.request(
            self.config.live,
            "/bulk_check",
            method="POST",
            body={"numbers": listed, "includeBusiness": include_business},
            query={"noBanStatus": no_ban_status, "includeBusiness": include_business},
            timeout=timeout,
            retries=retries,
        ).data

    def bulk_check_db_basic(
        self,
        numbers: Sequence[str],
        *,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> BulkDbResponse:
        """Check many numbers against the database only (basic info, max 1000)."""
        return self.http.request(
            self.config.live,
            "/phone-numbers/bulk-check/basic",
            method="POST",
            body={"numbers": _normalize_list(numbers, to_e164, 1000)},
            timeout=timeout,
            retries=retries,
        ).data

    def bulk_check_db_full(
        self,
        numbers: Sequence[str],
        *,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> BulkDbResponse:
        """Check many numbers against the database only (full records, max 1000)."""
        return self.http.request(
            self.config.live,
            "/phone-numbers/bulk-check/full",
            method="POST",
            body={"numbers": _normalize_list(numbers, to_e164, 1000), "fullInfo": True},
            timeout=timeout,
            retries=retries,
        ).data

    # ── Telegram ────────────────────────────────────────────────────────

    def get_telegram_profile(
        self,
        phones: Union[str, Sequence[str]],
        *,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> TelegramCheckResponse:
        """Check whether one or more numbers are on Telegram (experimental)."""
        items = [phones] if isinstance(phones, str) else list(phones)
        joined = ",".join(to_digits(p) for p in items)
        if not joined:
            raise ValidationError("At least one phone is required")
        return self.http.request(
            self.config.live,
            "/telegram/check",
            query={"phones": joined},
            timeout=timeout,
            retries=retries,
        ).data

    # ── Carrier ─────────────────────────────────────────────────────────

    def carrier_lookup(
        self,
        number: str,
        *,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> CarrierLookupResponse:
        """Carrier, line type and location for a number."""
        return self.http.request(
            self.config.live,
            f"/carrier/{to_digits(number)}",
            timeout=timeout,
            retries=retries,
        ).data

    def carrier_lookup_alt(
        self,
        number: str,
        *,
        page: Optional[int] = None,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> CarrierAltResponse:
        """Carrier data from an alternative source, with spam-report signals."""
        return self.http.request(
            self.config.live,
            f"/phone_data/{to_digits(number)}",
            query={"page": page},
            timeout=timeout,
            retries=retries,
        ).data

    # ── Cache-aware lookup (money saver) ────────────────────────────────

    def check_cached(
        self,
        number: str,
        *,
        mode: str = "cacheFirst",
        telegram: Optional[bool] = None,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
    ) -> WhatsAppEntry:
        """Cheapest-first lookup.

        - ``"cacheFirst"`` (default): read the cache/DB endpoint first, fall
          back to a paid live check only on a true miss.
        - ``"cacheOnly"``: cache only, never a live check.
        - ``"live"``: always a fresh live check.

        The returned entry carries ``_source`` (``"cache"`` or ``"live"``). An
        authoritative cached "not on WhatsApp" record counts as a hit.
        """
        digits = to_digits(number)

        if mode == "live":
            data = self.get_profile(
                number, telegram=telegram, timeout=timeout, retries=retries
            )
            return _tag(data, "live")

        res = self.http.request(
            self.config.cache,
            f"/number_cache/{digits}",
            query={"telegram": telegram},
            allow404=True,
            timeout=timeout,
            retries=retries,
        )
        body = res.data
        if _is_real_record(body) and not _is_cache_miss(body):
            return _tag(body, "cache")

        if mode == "cacheOnly":
            miss = body if isinstance(body, dict) else {}
            return _tag({"number": digits, "exists": False, **miss}, "cache")

        data = self.get_profile(
            number, telegram=telegram, timeout=timeout, retries=retries
        )
        return _tag(data, "live")


# ── helpers ─────────────────────────────────────────────────────────────


def _tri(value: Optional[bool]) -> Optional[str]:
    """Serialize a filter boolean explicitly ('true'/'false'), or drop if None."""
    if value is None:
        return None
    return "true" if value else "false"


def _normalize_list(
    numbers: Sequence[str], normalize: Any, max_len: int
) -> List[str]:
    if not isinstance(numbers, (list, tuple)) or len(numbers) == 0:
        raise ValidationError("numbers must be a non-empty list")
    if len(numbers) > max_len:
        raise ValidationError(
            f"Too many numbers: {len(numbers)} (max {max_len} per request)"
        )
    return [normalize(n) for n in numbers]


def _tag(entry: Any, source: str) -> WhatsAppEntry:
    base: Dict[str, Any] = dict(entry) if isinstance(entry, dict) else {}
    base["_source"] = source
    return base  # type: ignore[return-value]


def _is_real_record(data: Any) -> bool:
    """True when the body carries an actual record (not a bare miss marker)."""
    if not isinstance(data, dict):
        return False
    return isinstance(data.get("number"), str) or "exists" in data


def _is_cache_miss(data: Any) -> bool:
    """True only for a genuine ``NOT_IN_DATABASE`` miss (not an authoritative
    ``NUMBER_NOT_FOUND`` record)."""
    if not isinstance(data, dict):
        return True
    code = data.get("code")
    return isinstance(code, str) and bool(_NOT_IN_DATABASE.search(code))
