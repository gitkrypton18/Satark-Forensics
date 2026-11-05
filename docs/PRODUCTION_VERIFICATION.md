# Production verification

Run on 2026-11-02 on one Windows 11 laptop (Docker Desktop, Android emulators, no physical phone: the spare phone's battery was flat). Everything below was measured in this pass; nothing is estimated. Plan: [PRODUCTION_HARDENING_PLAN.md](PRODUCTION_HARDENING_PLAN.md). Limits: [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## Test suites

| Suite | Command (abridged) | Result |
|---|---|---|
| Backend | `pytest tests` in the backend image, disposable PostgreSQL on 127.0.0.1:55444 | **215 passed, 1 skipped** (was 153 at the start of the project's last audit; this pass added de-obfuscation, look-alike, cache, timeout, header, metrics and malformed-input tests) |
| ML | `python -m unittest discover -s tests` in the backend image | **174 OK, 7 skipped** |
| Browser extension | `node --test tests/shared.test.mjs` | **4 passed** |
| Android unit tests | `gradle testDebugUnitTest` (JDK 17, SDK 34, Gradle 8.7) | **12 passed** (`LocalRulesTest` 7, `PolicyTest` 5) |
| Android build | `gradle assembleDebug` | succeeded |
| Frontend | `tsc --noEmit`, `eslint .`, `npm run build` | type-check clean, lint clean, production build succeeded |

Not run: Android instrumented (on-device) tests, frontend component or end-to-end tests (none exist), and a dependency vulnerability scan.

## Emulator tests

Android 14 (API 34, Google APIs x86_64, WHPX acceleration), backend in Docker on the host reached at `10.0.2.2:8000`. Scripts: `scratchpad` copies of `emu_smoke.sh`, `emu_offline.sh`, `emu_network.sh`, driven with `adb`; logs were kept outside the repository.

| Profile | Result |
|---|---|
| Small phone, Nexus 4 profile 768×1280 | **13 of 13 checks passed** |
| Large phone, Pixel 5 profile 1080×2340 | **13 of 13 checks passed** |

The 13 checks: keyboard not raised at launch; a scam SMS in the background produces a High risk warning; the warning has Review, Report and Mark as seen buttons; the same message twice leaves one notification; three genuine messages (bank debit, Jio recharge, IRCTC OTP) add no warning; a 2,700-character message does not crash the service; no warning while Android alerts are denied; warnings resume when allowed; no warning while notification access is off; warnings resume when granted; counters record seen, checked and warned (for example seen 104, checked 21, warned 12, skipped 83 on one run); the app can be battery-exempt; opening the share screen sends nothing before Check.

Failure and degraded-network scenarios (large phone):

| Scenario | Observed |
|---|---|
| Service stopped, scam SMS arrives | Warning from the phone's own rules after **3 s** (first version waited the full retry schedule: **326 s**; fixed). The notification says it was checked offline; the retry continues in the background |
| Emulator network set to GSM speed with GPRS delay | Warning after 3 s. **Caveat:** the emulator's shaping may not throttle the host-loopback path to `10.0.2.2`, so this is weak evidence about slow networks |
| Wi-Fi and mobile data both off | Warning after 2 s (via the phone's rules) |
| App force-stopped, then a message arrives | Warning after 2 s. Android re-bound the listener without the app being opened on this emulator; behaviour on phones from other makers is not known |
| App reopened | Warning after 4 s |
| Hindi share intent | Devanagari renders correctly; preview shows "Shared from <app>. Nothing has been sent yet."; after Check, High risk with the Hindi OTP request detected by the language rule |

Screenshots in [`verification/`](verification): `large-main.png` (status, counters, per-app switches), `large-share-preview-hindi.png`, `large-share-result-hindi.png`.

Not tested: Android versions other than 14, phone-maker battery restrictions, TalkBack, WhatsApp and Telegram notifications (no accounts), real SMS (the emulator injects SMS through its console), foldables and tablets, long-run battery or memory use. **No battery or memory profiling was done**; the emulator's battery is simulated.

## Service latency

Public check endpoint, one worker, CPU only, loopback, 12 sequential then 16 concurrent requests at 8 at a time (rate limit raised for the measurement; unique texts so the cache does not help).

| Measure | Before | After |
|---|---|---|
| URL check, median | 38 ms | 28 ms |
| Message check, median | 96 ms | 64 ms |
| 8 concurrent message checks | median 189 ms, 41 req/s | median 186 ms, 42 req/s |
| Same text again (cache) | not available | about 3 to 15 ms |
| First request after start | about 18 s | models warmed at start-up; not re-measured separately |

Throughput is CPU-bound on a single worker. The Windows `localhost` IPv6 timeout makes naive local tests look like 2 seconds per call; use `127.0.0.1`.

## Detection spot checks (final backend)

| Input | Level | Note |
|---|---|---|
| Hindi, Gujarati and Hinglish scams asking for an OTP with a fake bank link | high | |
| Genuine Hindi and Gujarati OTP texts | low | minor language signals only; never "safe" |
| Genuine bank debit alert | no strong warning | |
| Genuine Amazon delivery with an amazon.in link | low | was medium before the official-link rule |
| Marketing spam, no link | low | |
| Government link (indianrail.gov.in) | no strong warning | "domain recognised, page not inspected" |
| Cyrillic look-alike of paytm, `hxxp`/`[.]` link, bidi and zero-width characters | high | |
| Shortened link alone | medium | destination hidden, link model suspicious |
| Punctuation only | no strong warning | |

These are 14 hand-written cases, a smoke test and not an accuracy estimate.

## Remaining release blockers

1. **No physical-phone run in this pass.** The earlier real-phone result (a Gmail scam produced a warning on a Samsung, Android 15) predates the v0.2 changes.
2. **WhatsApp and Telegram have never been tested.** Only Google Messages SMS and Gmail have been exercised.
3. **Hindi and Gujarati wording** has no native-speaker review.
4. **No hosting, domain or HTTPS.** The release app needs an `https://` address; none exists.
5. **No independent security review or dependency scan;** single-worker, in-memory rate limiting.
6. **Accuracy on real traffic is unmeasured** beyond the public datasets and one unlabelled inbox; the link model's false-alarm rate on unknown sites is not known.
7. **Staff pages** were not redesigned or re-audited.
8. **Play Store release** would need Google's approval for SMS and notification access; this build is for direct installation.

## Design pass (2026-11-03)

What was redone, against the brand pack (teal `#00D0A0` to cyan on near-black `#050A0D`, the eye-in-R lockup; see [BRAND.md](BRAND.md)).

| Surface | Change |
|---|---|
| Web shell | Sticky header with the lockup and a language pill, a bottom tab bar on phones (Check, Number, Learn, Report), skip link, quiet brand glow, footer that repeats the limits. The always-on starfield canvas was removed (distracting and a battery cost) |
| Web landing | Gradient headline, a quick-check box on the page itself (text handed to `/check` through session storage, never the address), four action cards, a three-step explainer, an honest "Protection that follows you" section for the Android app and extension (stating they are not in app stores) |
| Web check and lookup | Icon chips (one scrollable row on phones), 44 px controls, Ctrl+Enter, drag-and-drop, counter, privacy line; result as a severity card (icon, headline, main reason first, recommended action, labelled 0 to 100 meter), "what we checked" checklist with icons, report helper |
| Web states | Skeleton while checking, inline error with retry, stale-request cancel, duplicate-submit guard; staff list pages (history, audit, users, cases, graph) show a skeleton instead of a spinner |
| Android | Full lockup in the header and share screen, adaptive launcher icon (with monochrome layer), Android 12 splash with the mark, tinted result card with meter and fade-in, distinct names for Google and Samsung Messages |

Checks run on the web pages (built-in browser pane, dev server, 375 px and 1280 px viewports):
- Landing, check (including a real scam check end to end), and report pages looked at at phone and desktop widths.
- Automated sweep for unnamed controls, controls under 32 px, missing `alt`, heading count and horizontal scroll across the home, lookup, awareness and report pages. Findings and fixes: language buttons were 30 px high (now 40 px), help-bot suggestion chips were 26 px (now 40 px), the report page had no `h1` (added), the consent checkbox was 13 px (now 24 px). After the fixes the home and lookup pages reported no issues; awareness and report were not re-swept after their fixes.
- `tsc --noEmit` and `eslint` clean.

Real phone (Samsung SM-M146B, Android 15, USB tunnel, no Wi-Fi exposure): the v0.2 build with the new design installed over the old one. The status card showed the service reachable in 36 ms, notification checking on, warnings allowed, battery unrestricted. A link check showed the tinted High risk card with the 92/100 meter and the checklist. Screenshots: [`verification/real-phone-status.png`](verification/real-phone-status.png), [`verification/real-phone-result.png`](verification/real-phone-result.png).

Not done in the design pass: staff pages beyond loading skeletons (they sit behind sign-in and were not viewed), screen-reader testing, the awareness page's visual redesign, and a visual check of the Android splash (only its configuration and a clean build).

## Audit follow-up (2026-11-04)

Findings from the outside audit were checked against the code; those that held were fixed. What changed and how it was checked:

| Area | Change |
|---|---|
| Job queue | At most `JOB_MAX_QUEUE` (100) jobs are handed to the workers at once; the rest stay queued in the database and are pulled in as workers free up. New jobs and bulk files are refused with `503` and `Retry-After` when the queued plus running backlog reaches `JOB_MAX_BACKLOG` (1000). |
| Cases | A person who opens a case sees only the linked analyses they own, plus a count of hidden ones; case titles are not shown through another person's analysis. Covered by a PostgreSQL test with an administrator linking two analysts' jobs. |
| Evidence files | A deleted job's file is removed only after the database deletion has committed and only when no other job uses it. Unreferenced uploads are swept after a 10-minute grace period when retention is switched on. |
| Live URL checks | Name lookup (4 s) and each hop's connect, handshake and header read now share one time budget, so a slow or dripping server cannot hold a worker. |
| Production start-up | `APP_ENV=production` now refuses to start unless `COOKIE_SECURE=true`. `/api/v1/health/ready` also reports capabilities (reputation snapshot loaded and its size, live URL checks on/off, copilot LLM on/off); these do not affect readiness. |
| Copilot | Provider calls have one 20 s budget; phone numbers, links and handles are masked before facts reach a provider, and graph node ids are opaque. |
| Android | A message is checked only while consent and the service address still match the ones it was queued under; bad or oversized replies count as a service error; at most 40 checks wait at once, the rest use the on-device rules; the share screen says where the text goes. |
| Extension | Answers for a superseded navigation are ignored, the verdict cache is bounded, requests time out at 15 s, and pasted text has card numbers, Aadhaar-style numbers and one-time codes masked before it is sent. |
| Web | Uploaded-file checks can be cancelled like text checks; the landing page no longer promises "under a second" or that nothing is stored; `metadataBase` is set. |
| Media limits | Files are checked against a pixel (40 MP), page (50) and audio length (10 min) budget read from their own header before any decoder, OCR or transcription runs; over-budget files get 413. Media analysis runs on one resident worker with three waiting slots; beyond that a request gets 503 with Retry-After, and timed-out work keeps its slot until it really ends. |
| Android status | The status card shows what the service can check: models ready, phishing-list size (age unknown), live link checks on/off. Gaps are shown as gaps. |
| Dependencies | FastAPI 0.116.1 with Starlette 0.47.3 (was 0.115.6 / 0.41.3) and Next.js 16.4.5 (was 16.3.0). `npm audit --omit=dev` reports 0 vulnerabilities. A Python dependency scan was not run. |

Results after these changes:
- Backend: 245 passed, 1 skipped. This includes the PostgreSQL-backed tests, which each create and drop their own throw-away database on the compose server.
- ML: 180 run, all passed, 7 skipped.
- Extension: 8 passed.
- Android: 17 unit tests passed (7 rules, 10 policy, parser and status).
- Frontend: `tsc --noEmit` and `eslint` clean on Next.js 16.4.5; production image rebuilt and serving.
- Backend image rebuilt as a patch layer over the previous image and recreated; `/health/ready` reports the database and 10 classifiers ready and the OpenPhish snapshot loaded (299 URLs, capture time unknown).
- Real phone (Samsung SM-M146B): share-to-check of a fictional SBI scam message returned High risk and showed the new "Sent to your Satark service address" wording (screenshot: [`verification/real-phone-after-audit-fixes.png`](verification/real-phone-after-audit-fixes.png)). Re-run after the Android build was installed over USB: High risk, 100/100, same wording. The status card on the same phone lists the service coverage ([screenshot](verification/real-phone-service-coverage.png)).

Not done: an independent security review and a Python dependency vulnerability scan. The page and audio-length readings are header estimates (a file with an unreadable header is passed to the decoder, which rejects it if invalid), and Python cannot stop a running thread, so a timed-out analysis finishes in the background while still holding its slot.

## Intelligence layer (2026-11-04)

Added: Command Centre, Intelligence tabs, Incident Explorer with dossier popup, explain panel, graph filters and node report, copilot context and briefing, intelligence and incident PDFs, evidence manifest, demo mode. See [INTELLIGENCE.md](INTELLIGENCE.md).

Checked:
- Backend: 250 passed, 1 skipped (new PostgreSQL tests cover the overview counts and scoping, job summaries, copilot briefing and context, and the incident PDF plus manifest hashes).
- Frontend: `tsc --noEmit` and `eslint` clean.
- Both PDFs were rendered to images and read: tables, the stacked trend chart and the limitation text lay out on A4 without clipping.
- Incident page in the browser pane on the demo database: explain panel, signals, related analyses and decision history render; no horizontal overflow at 375 px on the incident page or `/insights`.

Not done: screen-reader testing of the new pages; the dossier popup and graph node report were not re-swept at phone width; no independent review.

## Android signed-in parity (2026-11-04)

Checked on the Samsung SM-M146B against the demo backend: 51 JVM unit tests pass; Command Centre, link graph (149 nodes, with filters), node selection, Incident Explorer with analyst decisions (recorded from the phone, confirmed on the service), Copilot with Groq on, app audit rerun (0 high, 2 caution, 7 minor of 29 user-installed apps) and the save-to-account round trip (a message shared on the phone appeared as a High risk job for the account). Details and gaps in [MOBILE.md](MOBILE.md), "Version 0.4".

Also checked: sign-out, folder scan with a real installer, Intelligence PDF share sheet. Not checked on the phone: the file-pick path, the device-report PDF share sheet, banking-app notifications.
