# Changelog

## 1.4.0

- Local MCP server: `uvx whatsapp-data-sdk mcp` starts it over stdio, with your key in `WHATSAPP_API_KEY`. The tools are the ones of the hosted server, `https://whatsapp-mcp.checkleaked.com/mcp`, so new tools need no update.
- `get_usage(days=...)` — `GET /usage`: requests left, when the key ends, how long the balance lasts and the use per day and endpoint. It is free. Direct keys only. From a terminal: `uvx whatsapp-data-sdk usage`.
- New exports: `KeyUsage` and `SDK_VERSION`.

## 1.3.0

- Removed `download_entire_database()`: the API no longer offers the full database download, on any tier. `GET /backup/info` answers 410 with `code: "FULL_DOWNLOAD_DISABLED"`, so older SDK versions get an error. `get_leaked_numbers_info()` is unchanged.

## 1.2.1

- `transport="rapidapi"`: the live host is now `whatsapp-number-validator18.p.rapidapi.com` (`RAPIDAPI_LIVE_HOST`). RapidAPI removed the `wp-data.p.rapidapi.com` listing in November 2026, so earlier versions no longer answer on that transport unless you pass `rapidapi_host`. The cache host (`wp-data-db-only.p.rapidapi.com`) and the default `proxy` transport are unchanged.
- Docs: since 2026-11-26 the validator listing returns the same records as a direct key, including the `linkedin` flag. Only `search_facebook_leak`, `search_linkedin`, `get_leaked_numbers_info` and `download_entire_database` are refused there, and the face-analysis, reverse-image and AI-report options are ignored.
- CI: Python 3.8 and 3.9 run on ubuntu-24.04 (ubuntu-latest no longer ships them); one failing version no longer cancels the rest.

## 1.2.0

- `search_linkedin(...)` — `GET /linkedin/search`: search the LinkedIn profile dataset by words (`q`), filters (`country`, `industry`, `job_role`, `company_size`, `salary`, `company`, `has`) or phone number (`number`), with cursor paging (`cursor` / `data["nextCursor"]`), `limit` and `whatsapp`. Each profile is crossed with the WhatsApp cache by number (`whatsapp`, cache-only — never a live lookup) unless `whatsapp=False`. Direct API keys only; on RapidAPI the API answers 403 (`AuthError`). New `TypedDict`s `LinkedInSearchResponse`, `LinkedInSearchPage`, `LinkedInSearchItem`, `LinkedInProfile`, `LinkedInWhatsAppInfo`, `LinkedInWhatsAppNumber`, `LinkedInWhatsAppSummary`.
- `get_profile` takes `linkedin=True` (sent as `linkedin=1`) to add the LinkedIn profiles (at most 3) whose phone matches the number: `WhatsAppEntry["linkedin"]` is `{"success": True, "profiles": [...], "count": n}` or `{"error": "...", "success": None}` (`LinkedInLookupResult`). Returned by the direct API and the RapidAPI WP Data / DB Only listings, not by the Number Validator listing.
- Query encoding: a list or tuple query value is now sent as the key repeated per item (`has=phones&has=emails`); an empty list is omitted.
- Retries: a 504 whose body `code` is `TOO_BROAD` is no longer retried (the same search would time out again; add words or filters). A 429 or 503 with `Retry-After` now waits that long before the retry instead of the exponential backoff, at most 30 s, within the configured `retries`. `HttpError.retry_after_ms` carries a 503's `Retry-After` (`RateLimitError.retry_after_ms` is unchanged).

## 1.1.0

- `search_facebook_leak(...)` — `GET /facebook-leak/search`: search the 2019 Facebook leak by name, email, location, workplace or phone number (`q`, `field`, `number`, `country_code`, `gender`, `has_email`, `whatsapp`, `page`, `limit`), each row crossed with the WhatsApp cache. Direct API keys only; on RapidAPI the API answers 403 (`AuthError`). New `TypedDict`s `FacebookLeakSearchResponse`, `FacebookLeakSearchPage`, `FacebookLeakSearchItem`, `FacebookLeakWhatsAppSummary`, `FacebookLeakBusiness`.
- WhatsApp username: `WhatsAppEntry["username"]` (the @handle, present only where WhatsApp offers usernames and the account set one); `search` takes `username` (handle or leading part, case-insensitive, leading `@` ignored) and `has_username` (sent explicitly as `true`/`false`).

## 1.0.0

- Initial release — Python port of the `whatsapp-data-sdk` npm package, with the same 17 endpoints and behavior.
- All endpoints: profile, breaches, pictures, device count, OSINT, search, Google-Maps/proximity, bulk checks, Telegram, carrier, and dataset Drive-links (MEGA tier).
- Cache-first `check_cached` (`cacheFirst` / `cacheOnly` / `live`).
- `proxy` and `rapidapi` transports (live + DB-only hosts).
- Full error taxonomy; per-request `timeout` / `retries`; Retry-After–aware backoff; POSTs not auto-retried.
- Not-found numbers resolve with `exists=False` (no raise); empty search returns an empty page.
- Typed (`TypedDict` responses, `py.typed`); one dependency (`requests`).
