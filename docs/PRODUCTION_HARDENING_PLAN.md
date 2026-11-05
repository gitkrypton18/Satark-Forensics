# Production hardening plan

Written 2026-11-02 after reading the existing code and measuring it. It lists what exists, what was changed in this pass, and what is deliberately left for later. Results of the checks are in [PRODUCTION_VERIFICATION.md](PRODUCTION_VERIFICATION.md); limits are in [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## 1. Measured baseline

| Measure (public check endpoint, one worker, CPU only) | Result |
|---|---|
| URL check, sequential, median | 38 ms |
| Message check, sequential, median | 96 ms (about two thirds is language identification) |
| 8 concurrent message checks | median 189 ms, about 41 requests per second |
| First request after process start | about 18 s while models load (now done at start-up, see below) |

A first measurement showed 2.1 s per request. That was a Windows `localhost` IPv6 timeout in the test client, not the service; the clients use `127.0.0.1` for measurements and the extension default now does too.

## 2. Capability matrix

| Area | Before this pass | After this pass | Still open |
|---|---|---|---|
| Check speed | Fast once warm; first request slow | Models and the language worker are warmed at start-up; repeat texts served from a 10-minute in-memory cache; 25 s analysis time limit with a clear 504 | Several uvicorn workers or a queue for heavy media at scale |
| Request tracing | None | `X-Request-ID` (accepted if safe, else generated), `Server-Timing`, JSON access log with path and status only | Log shipping |
| Metrics | None | Admin-only `/health/metrics`: latency p50/p95 per route, status totals, cache hits, job queue depth | Prometheus export, alerting |
| Evasion handling | Raw text analysed | Hidden characters, full-width letters, `hxxp`, `[.]`, `(at)`, spaced `http ://` undone before analysis, with a weak flag | More languages of obfuscation |
| Look-alike domains | Brand names, simple typos | Plus look-alike letters from other alphabets, punycode decoded, digits for letters, `rn` for `m`, mixed-alphabet labels | A fuller confusables table |
| Result shape | Level and reasons | Plus bounded score, main reason first, recommended action, engine version | Calibrated confidence (not justified yet) |
| Android | Warning notification | Onboarding, protection status screen, per-app switches, counters, retry with backoff, offline basic rules, de-duplicated warnings, action buttons, share preview, brand design | Real-device runs on several phone makers |
| Web check page | Worked | Stale-request cancel, duplicate-submit guard, skeleton, inline error with retry, clearer wording | Staff pages not re-audited |
| Job reliability | Persistent states, restart recovery, retries, idempotency keys (already present) | Unchanged | No circuit breaker for external providers; provider calls are off by default |
| Auth, CSRF, CORS, audit | Present | Unchanged; new headers added | Independent review |

## 3. Risks found

**Security** (see [SECURITY.md](SECURITY.md)): per-address in-memory rate limit that resets on restart and does not span workers; the trusted-domain list and the new cache are judgements that need review; upload sniffing and decompression limits were not re-audited in this pass.

**Performance:** language identification dominates message latency; a single worker serialises CPU work (about 41 requests per second measured). Fine for a demo and a small deployment, not for large public traffic.

**Android platform limits:** the notification listener sees notifications after Android posts them; it cannot block a link inside another app, cannot see content apps hide from notifications, and is subject to battery restrictions that vary by maker. SMS cannot be intercepted without a SIM and, in a store release, Google's approval. These are documented rather than worked around.

**UX gaps:** Hindi and Gujarati wording unreviewed; the staff pages keep the older design; screen-reader testing was not done with a real reader.

**Test gaps:** no physical-phone run in this pass (the spare phone was unavailable); no WhatsApp or Telegram accounts on the emulators; load tested only at 8 concurrent clients.

## 4. Phases and what "done" meant

| Phase | Definition of done | Status |
|---|---|---|
| 1 Backend reliability | Tracing, timing, time limit, cache, metrics, tests pass | Done for the public check path; job/auth hardening was already present |
| 2 Detection | De-obfuscation, look-alikes, bounded score, adversarial tests | Done for the cases listed in the tests; not a claim of universal detection |
| 3 Android | Lifecycle, status, retry, offline rules, share preview, action buttons, emulator-tested | Done and emulator-tested |
| 4 Frontend | Check page resilient and clearer; Android in brand colours | Check page and Android done; staff redesign not done |
| 5 Security review | Written findings | Partial: see SECURITY.md |
| 6 Emulator tests | Small and large profile, offline, permissions, share, restart | See PRODUCTION_VERIFICATION.md |
| 7 Performance | Measured before and after | Measured; one worker only |
| 8 Docs | Plan, verification, limitations, contracts | This set |
