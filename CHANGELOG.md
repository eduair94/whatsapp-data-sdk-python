# Changelog

## 1.0.0

- Initial release — Python port of the `whatsapp-data-sdk` npm package, with the same 17 endpoints and behavior.
- All endpoints: profile, breaches, pictures, device count, OSINT, search, Google-Maps/proximity, bulk checks, Telegram, carrier, and dataset Drive-links (MEGA tier).
- Cache-first `check_cached` (`cacheFirst` / `cacheOnly` / `live`).
- `proxy` and `rapidapi` transports (live + DB-only hosts).
- Full error taxonomy; per-request `timeout` / `retries`; Retry-After–aware backoff; POSTs not auto-retried.
- Not-found numbers resolve with `exists=False` (no raise); empty search returns an empty page.
- Typed (`TypedDict` responses, `py.typed`); one dependency (`requests`).
