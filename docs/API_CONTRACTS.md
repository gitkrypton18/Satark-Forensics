# Public API contracts

Base path `/api/v1`. The public endpoints need no sign-in, store nothing, and are rate-limited per address (`RATE_LIMIT_REQUESTS` per `RATE_LIMIT_WINDOW_SECONDS`, default 20 per minute). Every response carries `X-Request-ID` and `Server-Timing`; send your own `X-Request-ID` (8 to 64 characters of letters, digits, `.`, `_`, `-`) to correlate logs.

Errors: `422` invalid input, `413` text too long, `429` rate limited (`Retry-After`), `504` analysis exceeded `ANALYSIS_TIMEOUT_SECONDS` (default 25), `503` models not ready. Error bodies never contain input text.

## `POST /public/check`
Body `{ "kind": "message" | "url" | "email" | "transcript", "text": "..." }`, or a multipart `file` (image, PDF, email, audio).

Response (fields clients may rely on):

| Field | Meaning |
|---|---|
| `level` | `high`, `medium`, `low` or `insufficient_evidence`. Never "safe" |
| `score` | Bounded 0 to 100 summary of the evidence (not a probability) |
| `reasons` | Plain-language reasons, strongest first |
| `recommended_action` | What to do next for this level |
| `evidence` | `[{source, family, strength}]`: which kinds of evidence fired |
| `checks`, `trusted_owner` | For links: the checklist of what was examined, and the owner when the domain is recognised |
| `scam_type`, `kind`, `indicators`, `qr_codes`, `header_flags` | Extracted details |
| `limitations` | Why the result may be wrong |
| `engine_version` | Fusion version, for support and reproducibility |
| `stored` | Always `false` |

Before analysis the text is normalised (hidden characters, full-width letters, `hxxp`, `[.]`, `(at)` undone); a flag appears as a weak reason when something was disguised.

## `POST /public/check-batch`
`{ "items": [{ "kind": "message" | "url", "text": "<= 2000 chars" }] }`, 1 to 25 items, counted as one rate-limit hit. Returns `{ "results": [{ level, score, reasons, scam_type, kind, evidence, recommended_action }] }`.

## `POST /public/lookup`
`{ "kind": "phone" | "sender" | "upi", "value": "...", "claim": "none" | "bank" | "police_or_government" | "courier" | "prize_or_job" | "family_or_friend" }`. Same shape as a check plus `shown_as` (the value masked). Rules only; no reputation data.

## `POST /public/event`
`{ "event": "report_opened" | "report_copied" | "feedback_false_alarm" | "feedback_missed", "kind", "risk_level", "scam_type" }`. Counts only; no text is accepted.

## Operator
`GET /health/live`, `GET /health/ready` (models and database), `GET /health/metrics` (administrator session): latency per route group, status totals, cache hits and misses, job queue depth.

## Compatibility
Existing fields were kept; `score`, `recommended_action`, `engine_version`, `checks` and `trusted_owner` were added, and the `reasons` order changed to strongest first. Clients should ignore fields they do not know.
