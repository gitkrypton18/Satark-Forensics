# Security notes

What is in place, where, and what has not been done. This is a self-review, not an independent audit.

## In place

| Area | Control | Where |
|---|---|---|
| Sessions | HTTP-only, `SameSite=Strict` cookie, `Secure` configurable (`COOKIE_SECURE`), PBKDF2 password hashing, login throttling, role checks, token versioning | `backend/app/api/routes/auth.py`, `services/auth_service.py` |
| CSRF | State-changing requests that rely on the cookie must carry `X-Satark-CSRF: 1`; CORS allows only the configured frontend origin | `api/deps.py`, `main.py` |
| Public vs protected | `/public/*` endpoints need no sign-in and store nothing; investigator, case, graph, report and admin endpoints require a session and, for admin routes, the admin role | `api/routes/*` |
| Abuse | Per-address rate limit (`RATE_LIMIT_REQUESTS` per `RATE_LIMIT_WINDOW_SECONDS`), request size caps, upload type and size checks, bounded batch (25 items) | `core/ratelimit.py`, `services/file_ingestion.py`, `routes/public.py` |
| SSRF | Live link checks are **off by default** and, when enabled, resolve every hop, refuse private/loopback/link-local addresses, credentials, unusual ports, and cap redirects, time and size | `ml/src/url_checks.py` |
| Input validation | Pydantic models with `extra="forbid"`, enumerated kinds, length limits | `routes/public.py` |
| Output | Phone numbers and UPI IDs are never echoed in full; the extension and apps insert server text with `textContent`/native text views, never HTML | `services/identifier_check.py`, `extension/shared.js` |
| LLM | Off by default; grounded rephrasing only; keys only from the environment | `services/copilot_llm.py` |
| Private data | Local, masked, offline (`--network none`), never trained on or committed | [PRIVACY.md](PRIVACY.md) |
| Secrets | None in tracked files; `.env` is git-ignored; the extension and Android app contain no keys | `.gitignore`, `.env.example` |
| Android | Notification text is checked only after explicit opt-in; plain HTTP is allowed in debug builds only; backups disabled | `mobile/android/app/src` |
| Extension | Minimal permissions, optional host permissions requested per address, strict extension-page CSP | `extension/manifest.json` |

## Known gaps

- **No independent review or penetration test.** Dependency versions were not scanned for advisories in this pass.
- **Rate limiting is per address and in memory.** It resets on restart and does not coordinate across several workers; behind a reverse proxy the client address must be forwarded correctly.
- **Trusted-domain list** (`services/trusted_domains.py`) suppresses the link model for listed owners' domains. A compromised or abused subdomain of a listed domain would not be flagged by that model. Hosting, form, storage and link-shortening platforms are deliberately excluded.
- **Extension "protect while browsing"** sends the address of each non-listed site to the configured service. It is off by default and documented, but it is browsing-history sharing by nature.
- **The Android notification listener** sees all notifications once granted; the code only reads packages in `Policy.WATCHED_PACKAGES`, but that is a code-level promise, not an OS-enforced one.
- **XML parsing** of SMS backups uses the standard library parser on a file the user supplies on their own machine; do not point it at untrusted files.
- **Masking is pattern-based** and can miss free-form personal details.
- **Debug builds** of the Android app accept plain HTTP; do not distribute them.

## Reporting

Report suspected vulnerabilities to the repository owner privately rather than in a public issue.

## Added in the production hardening pass (2026-11-02)

| Control | Where |
|---|---|
| Request IDs on every response, accepted only if 8 to 64 safe characters; unsafe ones are replaced, never echoed | `core/observability.py` |
| JSON access log with method, path, status and duration only (no query string, no body) | `core/observability.py` |
| `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` on API responses; unhandled errors return a generic body with the request ID | `core/observability.py` |
| Analysis time limit (default 25 s) with a clear 504 | `routes/public.py` |
| Hostile-input handling: hidden characters, bidi overrides, full-width letters and defanged links normalised before analysis; look-alike alphabets and punycode judged on the letters a person sees | `services/text_normalizer.py`, `services/url_insights.py` |
| `/health/metrics` is administrator-only; metrics hold counts and timings, never content | `routes/health.py` |
| Result cache keyed by a SHA-256 of kind and text, memory only, 10-minute expiry, switchable off | `services/result_cache.py` |
| Android: release builds refuse `http://`, no raw notification text on disk, retries kept in memory only, signing keys from the environment | `mobile/android` |

Still open: an independent review, shared rate limiting across workers, dependency vulnerability scanning, and a re-audit of upload sniffing and decompression limits.

## Added in the audit follow-up (2026-11-04)

- Production refuses to start with `COOKIE_SECURE=false`.
- Job intake is bounded: in-memory queue of 100, durable backlog limit of 1000 (`503` with `Retry-After`).
- Case views are scoped per person; an administrator linking jobs from different people into one case does not expose one person's analysis or case title to another.
- Evidence files are deleted only after the database change commits, and unreferenced uploads are swept after a grace period.
- Live URL checks have a hard time budget for name lookup and header reads.
- Provider-bound copilot text has phone numbers, links and handles masked; graph node ids sent to a provider are opaque.
- Dependencies raised: FastAPI 0.116.1, Starlette 0.47.3, Next.js 16.4.5.
- Image, PDF and audio files are refused above 40 megapixels, 50 pages or 10 minutes, and media analysis runs on a small fixed pool (503 when full).
