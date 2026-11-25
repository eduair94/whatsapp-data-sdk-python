# Changelog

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
