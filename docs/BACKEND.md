# Backend Design

Continuation: [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md), [DELIVERY_PLAN.md](DELIVERY_PLAN.md), and [ML_TRAINING.md](ML_TRAINING.md). Bundle/resource locations are documented in [DATA_RESOURCES.md](DATA_RESOURCES.md).

## 1. Responsibilities

The backend owns validation, authorization, evidence metadata, analysis orchestration, entity resolution, risk assessment, investigation state, campaign correlation, search, audit records, and all external-provider adapters. The frontend must never connect directly to the database or provider APIs.

## 2. Current application layout

```text
backend/
├── app/
│   ├── api/
│   │   ├── router.py
│   │   └── routes/
│   │       ├── analyze.py          POST /api/v1/analyze (synchronous)
│   │       ├── audit.py            GET /audit (administrators)
│   │       ├── auth.py             /auth/register, login, me, logout, change-password, users
│   │       ├── jobs.py             /jobs (create, list, status) — background analysis
│   │       └── health.py           /health/live, /health/ready (DB + model registry)
│   ├── api/deps.py                 current_user / require_admin dependencies
│   ├── core/
│   │   ├── config.py               environment-only settings
│   │   ├── database.py             read-only PostgreSQL probe
│   │   └── ratelimit.py            in-memory per-IP limiter
│   ├── domain/
│   │   └── contracts.py
│   ├── services/
│   │   ├── ml_service.py           fixed-path adapter over ml/src (src.analyze_local)
│   │   ├── file_ingestion.py       type/magic-byte/size validation, temp + durable storage
│   │   ├── analysis_service.py     single finalization path (model run + fusion + status)
│   │   ├── auth_service.py         password hashing, signed tokens, throttling, roles
│   │   ├── auth_store.py           users table (PostgreSQL)
│   │   ├── audit_store.py          append-only audit log
│   │   ├── retention.py            optional purge of old jobs, evidence and audit entries
│   │   ├── job_store.py            PostgreSQL job state, idempotency, crash recovery
│   │   ├── job_runner.py           bounded worker pool, retry of transient failures
│   │   └── risk_fusion.py          deterministic risk fusion and explanations
│   └── main.py
├── tests/
├── Dockerfile
└── requirements.txt
```

The current code provides startup, environment-only configuration, health/readiness, domain contracts, and the synchronous research analysis endpoint described in section 2a. Persistence, jobs, authentication and the remaining modules below are still target structure.

## 2a. Implemented: synchronous analysis endpoint (Phase 1 + risk fusion)

Verified 2026-10-31 on the Windows host (not in a container). Evidence: 37 backend tests and 96 ML tests pass; `/health/ready` returned 200 against a real pgvector container; synthetic PNG, PDF, EML and WAV uploads each returned 200 through the API. Synthetic samples prove wiring only, not accuracy.

**Request.** `POST /api/v1/analyze` takes either JSON `{"kind": "message|url|email|transcript", "text": "..."}` (unknown fields, including any path or model option, are rejected with 422) or multipart with one `file` part (png, jpg, pdf, eml, wav, mp3). The extension must match the file's magic bytes; limits are 10 MB (25 MB audio) and 100,000 text characters. Uploads are written to a server-created temporary path and deleted after the call.

**Trusted model path.** The pipeline resource root comes only from `ML_RESOURCES_DIR`; the registry is `trained_models/deployment_selection.json` beneath it and the `ml` source comes from `ML_SOURCE_DIR`. No request value reaches model loading, and no `.joblib` is ever loaded from an upload.

**Response.** The unmodified `src.analyze_local` result (labels, uncalibrated scores, indicators, language evidence, reputation status, `review_required`, warnings, `media` for files) plus:

- `assessment_status`: always `research_assessment_review_required`
- `verdict`: always `unknown_insufficient_evidence`
- `risk_assessment`: `risk_level`, `reasons`, `signals`, `limitations`, `basis`, `calibrated: false`

**Risk fusion** (`app/services/risk_fusion.py`, `deterministic_rules_v1`). Rules only; no fitted weights. Levels are `high`, `medium`, `low`, `insufficient_evidence`; there is no safe level, and a benign label or empty feed lookup yields `insufficient_evidence`. Signals carry an evidence family (`text`, `url`, `reputation`). `high` requires a feed listing or moderate signals from two different families, e.g. text model plus URL model. Message, intent and social heads read the same text and do not corroborate each other: a legitimate OTP message that the models flag stays `medium` and gets an explicit false-positive limitation. Rules are heuristics and must be re-reviewed when models, calibration or hard-negative data change.

**Protections.** Restricted CORS (`FRONTEND_ORIGIN`), per-IP rate limit (in-memory, per process), concurrency cap for inference, readiness requiring both database and model-registry load, database credentials from environment only (compose refuses to start without `POSTGRES_PASSWORD`).

**Known limits.** `/analyze` is synchronous, so use `/jobs` for audio and large files. Authentication, the audit log, evidence storage and the container image are described in sections 2c and 2d. Not built: artifact/observation/entity/incident tables and routes, a migration tool, S3 evidence storage, and a shared (multi-process) lockout and job lease. OCR errors (for example `http` read as `hittp`) pass through to the classifiers.

## 2b. Implemented: background jobs and persisted results

Verified 2026-10-31: 51 backend tests (including a lifecycle test against real PostgreSQL, enabled by `SFIC_TEST_DATABASE_URL`) and 96 ML tests pass; a live run completed a text job and a synthetic WAV job through the API and persisted both.

- `POST /api/v1/jobs` returns `202` with `{id, status, status_url}`. Body is the same JSON as `/analyze` or a multipart `file`. An optional `Idempotency-Key` header (max 128 chars) makes retries safe: a repeated key returns the original job and dispatches nothing.
- `GET /api/v1/jobs/{id}` returns `status` (`queued`, `running`, `succeeded`, `failed`), `attempts`, timestamps, the same result body as `/analyze` once succeeded, and a short `error` type on failure. The stored request (evidence text or server path) is never echoed. This route is not rate limited because clients poll it and ids are unguessable UUIDs.
- **Evidence.** Background file jobs keep the original upload in `UPLOAD_DIR`, named by its SHA-256; the client filename never reaches the filesystem. The synchronous path still uses a temp file that is deleted. There is no retention or deletion policy yet.
- **Retries and recovery.** A claim is atomic (`queued` to `running`, one claimant). Transient failures (model unavailable, runtime or OS errors) return the job to the queue until `JOB_MAX_ATTEMPTS`; bad input fails immediately. On startup, jobs left `running` by a crash are requeued, or failed when attempts are exhausted. Recovery assumes a single API process; running several workers needs a lease/heartbeat first.
- **Upload limits.** A declared `Content-Length` above the cap is refused with `413` before the body is parsed. A client that omits the header is still bounded by the per-file check after reading.
- Both endpoints share `analysis_service.run`, so fusion, status and wording cannot drift.

Open: artifact/observation/entity/assessment tables and routes, evidence retention, a lease for multiple workers, container-portable registry paths.

## 2c. Implemented: authentication and authorization

Verified 2026-10-31: 66 backend tests (including real-PostgreSQL tests for the user table and job store) and a live run against the real server and database.

- **Accounts.** A `users` table in PostgreSQL: unique lowercase `username`, `password_hash`, `role` (`admin` or `analyst`), `token_version`, `disabled`. Passwords use PBKDF2-HMAC-SHA256, 210,000 iterations, a per-user salt, constant-time comparison, and a dummy hash for unknown usernames so timing does not reveal which usernames exist. Minimum length is `AUTH_MIN_PASSWORD_LENGTH` (default 10).
- **Tokens.** Short-lived HS256 tokens (default 12 h) sent as `Authorization: Bearer`. A token carries `token_version`; it is checked against the database on every request, so changing the password or disabling the account signs out all earlier tokens at once. `AUTH_SECRET` (at least 32 characters) is required when `APP_ENV=production`; the server refuses to start without it. In development a random per-process key is used and tokens end on restart.
- **Sign-up policy.** The first account ever registered becomes `admin` (the check and insert are serialized by a table lock). After that, `POST /auth/register` returns 403 unless `AUTH_ALLOW_SIGNUP` is on; administrators create accounts with `POST /auth/users`. `ADMIN_USERNAME`/`ADMIN_PASSWORD` can create the first admin at startup if no users exist.
- **Throttling.** `AUTH_MAX_FAILED_LOGINS` (default 8) failures lock a username for `AUTH_LOCK_MINUTES` (default 5); `/auth/*` write routes also share the per-IP rate limit. Lockout state is in memory (per process).
- **Endpoints.** `POST /auth/register`, `POST /auth/login`, `GET /auth/me`, `POST /auth/logout` (stateless; the client drops its token), `POST /auth/change-password` (returns a fresh token), and admin-only `GET /auth/users`, `POST /auth/users`, `POST /auth/users/{username}/disable|enable` (an admin cannot disable themself).
- **Protected routes.** `/analyze`, `/jobs` (create, list, status) require a valid token. A job belongs to its creator: other analysts get 404, administrators can see every job, and `GET /jobs` lists the caller's recent jobs (all jobs for admins). Idempotency keys are scoped per user.

Known limits: lockout state is not shared across processes (the image runs one worker); there is no refresh token, password-reset email or multi-factor step. Sessions are HTTP-only cookies (section 2d), not tokens held by JavaScript.

## 2d. Sessions, audit, evidence, retention and containers

Verified 2026-10-31: 88 backend tests pass with PostgreSQL and the real resources (82 passed and 6 skipped in a fresh environment without them); the Linux container ran every input type against the real models.

- **Cookie sessions and CSRF.** Login, registration and password change set `satark_session`: HTTP-only, `SameSite=Strict`, `Secure` when `COOKIE_SECURE=true`, `Max-Age` equal to the session length. JavaScript never sees the token. A bearer header still works for API clients and wins over the cookie. A cookie-authenticated request that changes state must carry `X-Satark-CSRF: 1`; bearer requests are exempt. `POST /auth/logout` always succeeds and clears the cookie. The token body is still returned for non-browser clients.
- **Audit log.** `audit_log` is append-only: sign-in, failed sign-in (attempted username only), registration, logout, password change, user create/disable/enable, job submission, synchronous analysis and evidence views, each with actor, time, detail and client address. Writing an entry can never fail a request (errors are logged). `GET /api/v1/audit?limit=&actor=&action=` is administrator-only.
- **Evidence.** `GET /api/v1/jobs/{id}/evidence` returns the original upload to its owner or an administrator (everyone else gets 404). The path must resolve inside `UPLOAD_DIR`; the content type comes from the validated extension (images and audio inline, PDF and EML as downloads); responses carry `nosniff`, a sandboxing CSP and `no-store`. Job details include an `evidence` descriptor but never the server path.
- **Retention.** `UPLOAD_RETENTION_DAYS` (and `AUDIT_RETENTION_DAYS`) default to 0 (keep everything). When set, finished jobs and their evidence files older than N days are purged at startup and every 6 hours; a file shared with another job is kept, paths outside the evidence directory are never touched, and abandoned partial uploads are removed.
- **Portability.** The model registry records absolute Windows paths; `locate_bundle()` resolves each bundle relative to the registry's own folder, so the unchanged registry loads under `/resources`. Bundled Windows programs (`tesseract.exe`, `ffmpeg.exe`, the isolated Python) are used only on Windows; elsewhere the system `tesseract` and `ffmpeg` and an in-process fastText are used.
- **Images.** `backend/Dockerfile` is a multi-stage build from the repository root (non-root user, health check, one worker, `--proxy-headers`); `WITH_MEDIA=false` omits OCR, audio and language ID. The `ml/src` files that the models pin by SHA-256 are copied unchanged. See [DEPLOYMENT.md](DEPLOYMENT.md).

## 2e. Evidence analysis beyond text, analyst workflow

Verified 2026-10-31 (backend 98 passed against a disposable PostgreSQL; ML modules covered by their own tests).

- **QR codes** (`ml/src/qr_extraction.py`, zxing-cpp, local). Images and PDF pages are scanned; each decoded payload is classified (link, UPI payment request with parsed payee/amount, phone/SMS, email, Wi-Fi, login-code secret, ...), appended to the text as `[QR] ...` lines, and URLs go to the URL model. Destinations are never opened. If the scanner is missing or fails the result says so and requires review. When a QR payload is the only text, message-text models are ignored (`text_source = qr_only`).
- **Email headers** (`ml/src/email_headers.py`). From / Reply-To / Return-Path mismatches, display-name trick, DKIM domain alignment, the Received chain, and Authentication-Results / Received-SPF *as claims written by whichever server added them*. Nothing is verified by default. With the operator switch on and the user's opt-in, DKIM is checked cryptographically (DNS lookup of the signer's key); SPF and DMARC are not verified by this system.
- **Live link checks** (`ml/src/url_checks.py`, opt-in). Header-only requests, redirect chain and TLS certificate. Off unless `URL_CHECKS_ENABLED=true` **and** the job sets `network_checks` (JSON field or multipart form field). Every hop is resolved by the server and must be a public address (private, loopback, link-local, CGNAT, multicast, reserved, IPv4-mapped and tunnelling prefixes are refused, as are decimal/octal/hex IPv4 forms); the connection is pinned to the validated address; only ports 80/443, no credentials in URLs, HEAD only, at most 5 redirects, 5 s connect timeout, 20 s per URL, at most 5 URLs per job. A request cannot set the operator switch. "Blocked" and "unavailable" are statuses, not verdicts. Domain-age (RDAP) lookup is **not** implemented.
- **Decisions.** `POST/GET /api/v1/jobs/{id}/decisions` with `confirmed_fraud | suspicious | not_fraud | needs_more_information` and a note (max 2000). Append-only; the newest counts; allowed only on finished jobs by the owner or an administrator; audited as `decision.add`.
- **Cases.** `POST/GET /cases`, `GET/PATCH/DELETE /cases/{id}`, `POST /cases/{id}/jobs`, `DELETE /cases/{id}/jobs/{job_id}`. Owner-scoped (administrators see all). Deleting a case keeps its analyses. Audited.
- **Related evidence.** `GET /jobs/{id}/related` returns other succeeded jobs sharing an exact URL, email, phone, UPI handle, QR payment handle or file SHA-256. Owner-scoped. A match shows reuse, not who is behind it. No fuzzy matching.
- **Delete.** `DELETE /jobs/{id}` removes the job, its decisions and case links, and the stored original file unless another job uses the same file; paths outside `UPLOAD_DIR` are never touched. Audited as `job.delete`.

**Risk fusion `deterministic_rules_v2`** adds signal families `headers`, `network`, `payment` and offline URL structure (raw-IP host, punycode, embedded credentials), all *weak* except a display-name/address mismatch and an invalid TLS certificate (*moderate*). `high` still needs a feed listing or moderate signals from two different families. Missing DKIM alone yields no signal. OTP handling was **not** relaxed: no hard-negative data exists yet to justify it. The "not inspected" limitation is replaced by a header-only wording only when a check actually ran.

## 2f. Public Check page (problem statement PS000102: citizens, students, employees)

Official problem: PS000102 "Smart System for Detecting Phishing and Cyber Fraud" (District Development Office, Kachchh). Expected outcomes: early identification of suspicious communications, improved cyber awareness, faster reporting of cyber incidents.

- **No sign-in.** `/check` (frontend) calls `POST /api/v1/public/check` with `{kind, text}` or a multipart `file`. It runs the same analysis as the investigator flow but stores nothing: no job row, uploads use a temp file that is deleted, live link checks are never available. The answer is reshaped for a non-expert (`citizen_view`): plain level, up to five reasons, suspected scam type, extracted links/numbers/QR payloads. It never says "safe". Existing per-IP rate limiting still applies. Switch off with `PUBLIC_CHECK_ENABLED=false`.
- **Report helper.** After a risky result the page prepares a copyable summary (when, how it arrived, amount lost, links seen) and points to the national helpline 1930 and cybercrime.gov.in. The visitor submits the report themselves; nothing is sent from here.
- **Awareness.** `/awareness`: five habits, eleven scam-type cards (ten intents the model predicts plus digital arrest) and a browser-only password check (the password is never sent).
- **Languages.** English, Hindi, Gujarati for these pages (`frontend/lib/citizen-content.ts`). Hindi and Gujarati were drafted, not professionally translated; get a native speaker to review them. The model's "reasons" list is still English.
- **Send a report to the district office.** After a risky result the visitor can tick a consent box and send the summary (optionally with a phone or email) to this system's administrators. It is stored in `citizen_reports` with a reference number (`SK-XXXXXXXX`) and says plainly that it is **not** a police complaint. Administrators triage it on the "Citizen Reports" page (new, reviewing, forwarded, closed, plus a note); each change is audited. `POST /public/report` requires `consent: true`; `GET /reports` and `PATCH /reports/{id}` are administrators only.
- **District totals.** `public_events` stores only: time, event (`check`, `report_opened`, `report_copied`), content kind, risk level, scam type. `GET /api/v1/stats/public-usage` (administrators) feeds a card on the Overview.

## 2g. Link graph, investigative copilot, dataset ingest

Full design, safety rules, endpoints and key setup: [COPILOT_AND_GRAPH.md](COPILOT_AND_GRAPH.md). In short: `graph_service` (NetworkX over analyses, cases, decisions and consented citizen reports; owner-scoped, cached by data fingerprint), `copilot_service` (fast entity lookups plus a router to fixed parameterised queries; never builds SQL from the question; optional Gemini/Groq phrasing validated by `copilot_llm`), `help_bot` (public FAQ by TF-IDF), `POST /ingest/bulk` (CSV/JSON to one case, one job per row), `GET /cases/{id}/report.pdf`. Verified 2026-10-31: 144 backend tests pass (including PostgreSQL-backed flows against a throw-away database); the live Gemini/Groq calls were tested only with mocked HTTP.

## 3. Target module boundaries

```text
app/
├── api/              HTTP routing, dependencies, error mapping
├── auth/             identity, roles, permissions, workspace scope
├── artifacts/        intake, metadata, hashing, storage coordination
├── analysis/         job orchestration and extraction outputs
├── entities/         normalization, resolution, aliases, relationships
├── risk/             signals, rules, assessments, explanations
├── incidents/        case workflow, notes, assignment, disposition
├── campaigns/        cross-incident correlation and confirmation
├── search/           exact, full-text, graph, and vector retrieval
├── copilot/          scoped retrieval, citations, answer policies
├── audit/            security and investigator action history
├── integrations/     provider-specific adapters
├── persistence/      repositories, transactions, database models
├── core/             config, logging, errors, telemetry
└── domain/           provider-independent types and invariants
```

API handlers should remain thin: authorize, validate, call an application service, and map its result. Domain rules belong in services or domain objects; SQL and provider SDK calls belong behind repositories and adapters.

## 4. API conventions

### Base paths

- Public application API: `/api/v1`
- Liveness: `/api/v1/health/live`
- Readiness: `/api/v1/health/ready`
- Generated API documentation: `/docs`

### Proposed resource routes

```text
POST   /api/v1/artifacts
GET    /api/v1/artifacts/{artifact_id}
GET    /api/v1/artifacts/{artifact_id}/observations
POST   /api/v1/artifacts/{artifact_id}/analysis-jobs
GET    /api/v1/analysis-jobs/{job_id}

GET    /api/v1/entities
GET    /api/v1/entities/{entity_id}
GET    /api/v1/entities/{entity_id}/relationships

GET    /api/v1/risk-assessments/{assessment_id}
POST   /api/v1/risk-assessments/{assessment_id}/reviews

POST   /api/v1/incidents
GET    /api/v1/incidents/{incident_id}
PATCH  /api/v1/incidents/{incident_id}
POST   /api/v1/incidents/{incident_id}/artifacts
POST   /api/v1/incidents/{incident_id}/notes

GET    /api/v1/campaigns
GET    /api/v1/campaigns/{campaign_id}
POST   /api/v1/campaigns/{campaign_id}/confirm

GET    /api/v1/search
POST   /api/v1/copilot/queries
```

These routes are design targets and must not be treated as implemented until they exist in the generated OpenAPI document.

## 5. Response and error shape

Collection responses should provide `items` and a continuation cursor. Errors should follow one stable structure:

```json
{
  "error": {
    "code": "artifact_unsupported_media_type",
    "message": "The submitted file type is not supported.",
    "correlation_id": "01J...",
    "details": {}
  }
}
```

Do not expose stack traces, SQL details, credentials, provider payloads, or sensitive evidence in errors.

## 6. Artifact ingestion contract

1. Authenticate and authorize the submitting user.
2. Validate declared and detected media type, size, and safe filename.
3. Stream the content while computing SHA-256; do not load large evidence fully into memory.
4. Run configured safety checks before making content available to processors.
5. Store the original evidence immutably and persist its provenance metadata.
6. Create an analysis job and return the artifact and job identifiers.
7. Make retries idempotent through a client idempotency key and content hash.

## 7. Analysis and risk services

- Extractors write observations, not final incident decisions.
- Normalizers convert observations to canonical indicator forms while preserving raw values.
- Entity resolution links observations to canonical entities with explicit confidence and method.
- The risk engine consumes versioned signals and emits a new immutable assessment.
- Reasons reference observations or intelligence records; a score without evidence is invalid.
- Analyst reviews create separate review/decision records.

## 8. Copilot boundary

The copilot service receives an authenticated scope such as an incident or campaign. It retrieves only records authorized for that scope, builds a bounded context, invokes an approved model adapter, validates citations, and returns claims with source references. It must not have unrestricted database or object-storage access.

## 9. Configuration

Configuration comes from environment variables or a deployment secret manager. Required startup settings must fail closed when missing. `.env.example` contains safe local examples only; real secrets must never be committed.

## 10. Backend completion checklist

- API schema and domain invariants are defined.
- Authorization and workspace scoping are enforced.
- Transaction and idempotency boundaries are explicit.
- Audit events cover material reads and writes.
- Unit and integration tests pass against PostgreSQL/pgvector.
- Failures are observable without logging sensitive evidence.
- OpenAPI and this document match implemented behavior.

## 11. Proposed classifier integration contract

Training finishes outside request handlers. Worker startup loads explicitly selected trusted bundles for URL, message, email, and transcript tasks and verifies checksums, label order, preprocessing/feature schema, dependency compatibility, and model version. Reuse ml/src feature logic rather than independently rewriting training and inference transformations. Initial scikit-learn bundles include vectorizers; E5-based classifiers also pin encoder/pooling/prefix/truncation/chunking configuration.

Use configurable read-only resource/model mounts; the API container cannot assume Windows host paths exist internally. No mount or environment setting described here is implemented yet. Do not serialize notebook state as the deployment interface or load untrusted model pickles from uploads.

Adapters should return task/label scores, selected class or review outcome, input coverage, model version, preprocessing version, timing, and safe failures. Rule observations and reputation matches carry their own evidence/snapshot references. Explanations must cite supported signals; feature associations do not prove criminal intent, and weighted risk is not automatically a calibrated probability.

Application flow: create Artifact and durable job -> return IDs -> worker preserves extraction provenance and runs applicable adapters -> transactionally persist observations, entities, assessment/reasons and model references -> frontend fetches job/results. The existing proposed POST artifacts ingestion flow can create its initial job; POST artifact analysis-jobs supports explicit reanalysis and must avoid duplicate initial jobs.

Job states remain queued/running/completed/failed/cancelled. For partial component failures, persist per-component completion/availability and coverage rather than silently declaring all analysis complete. Retries must not duplicate evidence/results. Keep prior assessments when models change. Missing models should fail required readiness or explicitly disable optional capabilities, not trigger undisclosed online downloads or fabricated safe outputs.

First acceptance path: a real message containing a URL is submitted, analyzed by selected saved bundles, persisted with evidence-backed reasons and versions, and retrieved after reload. Frontend/job state must reflect actual work. Add OCR/email adapters next, and speech only after gated-model access and runtime verification. No training is launched by evidence submission.

## 2h. Report tracking, office alerts, trends (2026-11-01)

Added to match PS000102 (see [PS_ALIGNMENT_AUDIT.md](PS_ALIGNMENT_AUDIT.md)). Public: `GET /public/report/{reference}` (status and dates only; unknown and malformed references both return 404), `GET /public/advisories` (active alerts, no author). Administrators: `GET/POST /advisories`, `PATCH/DELETE /advisories/{id}`, `GET /stats/report-trends?weeks=`, `GET /reports/export.csv` (audited; cells starting with `= + - @` are prefixed to stop spreadsheet formula injection). Table `advisories` is created with the other public tables. Tests: `backend/tests/test_office_postgres.py`.
