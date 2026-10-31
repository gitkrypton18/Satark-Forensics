# Frontend and Backend Integration

Delivery/context references: [DELIVERY_PLAN.md](DELIVERY_PLAN.md) and [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md). Model evaluation/status boundaries are defined in [ML_TRAINING.md](ML_TRAINING.md).

## 1. Purpose

This document defines how the Next.js investigator interface communicates with the FastAPI backend. It keeps transport details, authorization, loading states, and error behavior consistent across features.

## 2. Integration boundary

- The browser communicates only with the versioned backend API.
- The frontend never reads PostgreSQL or object storage directly.
- External intelligence and AI providers are called only by backend adapters.
- Authorization is enforced by the backend even when the UI hides unavailable actions.
- Generated API types should come from the backend OpenAPI document once stable resource routes are implemented.

## 3. Configuration

`NEXT_PUBLIC_API_BASE_URL` identifies the browser-visible API base URL.

```text
Local:      http://localhost:8000/api/v1
Deployed:   https://<api-host>/api/v1
```

Do not place API keys, database credentials, provider secrets, or private service URLs in `NEXT_PUBLIC_*` variables because they are exposed to the browser bundle.

## 4. Recommended frontend structure

```text
frontend/
├── app/
│   ├── artifacts/
│   ├── entities/
│   ├── incidents/
│   ├── campaigns/
│   └── search/
├── components/
│   ├── evidence/
│   ├── risk/
│   ├── graph/
│   └── shared/
├── lib/
│   ├── api-client.ts
│   ├── api-types.ts
│   ├── errors.ts
│   └── auth.ts
└── hooks/
```

The frontend is now the Trinetra Forensics interface adapted to Satark (see the implemented-frontend section at the end of this document). The structure above remains a target for later features such as incidents and campaigns.

## 5. API client rules

- Use one typed API client for base URL, authentication, correlation IDs, serialization, and error parsing.
- Pass `Accept: application/json` and an appropriate `Content-Type` for JSON requests.
- Use multipart upload or signed-upload flows for binary evidence; never encode large files in JSON.
- Propagate an idempotency key for retryable create actions.
- Treat non-2xx responses as structured application errors rather than generic exceptions.
- Abort obsolete requests when the user changes route, query, or selection.
- Do not retry authorization, validation, or conflict responses automatically.

## 6. State ownership

- **URL state:** search terms, filters, sort order, selected tabs, and shareable view state.
- **Server state:** artifacts, jobs, entities, assessments, incidents, campaigns, and permissions.
- **Local UI state:** modal visibility, unsaved form input, temporary selection, and presentation preferences.
- **Upload state:** selected files, client validation, transfer progress, and server acknowledgement.

Avoid copying the same server record into multiple client stores. Cache records by stable ID and invalidate only the affected queries after a mutation.

## 7. Core interaction flows

### Artifact submission

1. Validate file count, size, and supported type in the UI for immediate feedback.
2. Submit evidence and display transfer progress.
3. Receive `artifact_id` and `analysis_job_id`.
4. Navigate to the artifact view and show the original evidence metadata immediately.
5. Subscribe or poll for analysis status with bounded backoff.
6. Render observations and risk reasons as they become available.
7. Preserve a failed state with retry guidance; never imply analysis completed when it did not.

### Incident workspace

1. Load incident metadata and permissions first.
2. Load evidence timeline, entity links, assessments, and notes as independent panels.
3. Mutations use optimistic UI only when rollback is safe; assignment and disposition changes should wait for server confirmation.
4. Show who made a decision, when it was made, and whether it was automated or analyst-authored.

### Copilot query

1. Send the active investigation scope and user question, not an arbitrary client-built evidence dump.
2. Display streaming progress only when the backend supports it.
3. Render source citations beside each relevant claim.
4. Clearly style uncertainty, inference, missing evidence, and refusal states.
5. Never execute a suggested action automatically.

## 8. Loading, empty, and error states

Every data panel must distinguish:

- Initial loading
- Refreshing existing data
- Empty but valid result
- Permission denied
- Validation failure
- Dependency/provider delay
- Analysis failure with retry option
- Offline or unreachable API

The UI must not convert missing, queued, or failed analysis into a zero-risk result.

## 9. Risk presentation

- Display score and level together with reasons and evidence references.
- Show confidence separately from risk severity.
- Identify the assessment version and whether an analyst reviewed it.
- Allow users to open the exact supporting artifact or observation.
- Use colour as a secondary cue; labels and icons must remain understandable without colour.

## 10. Security requirements

- Render evidence as inert content; sanitize any rich text and block active HTML.
- Do not persist sensitive evidence in local storage, analytics, or client logs.
- Use secure authentication cookies where supported and protect state-changing requests against CSRF.
- Prevent URLs from becoming executable links until their safety state and display policy are known.
- Apply permission checks to routes, controls, downloads, and exports, while relying on backend enforcement as authoritative.

## 11. Contract validation

Integration is accepted when frontend type generation, backend OpenAPI, API contract tests, and end-to-end flows agree. A screen mockup or hard-coded response is not integration completion evidence.

## 12. Model results and first integrated workflow

First deliver a submitted message with an embedded URL, real job progress, persisted observations and assessment, source-linked explanations, and reloadable results. Display classifier task/category separately from overall risk level and review status; general spam must not silently become confirmed financial fraud. Show model/version and analysis coverage when relevant to interpreting a result.

Screenshot views retain original image and extracted text; audio views distinguish uploaded audio from text-only transcript analysis. Expose OCR/ASR failures and unavailable gated-model capabilities explicitly. Similarity results are proposed related evidence, not confirmed campaigns. Missing feed matches or unavailable analysis must never become a safe badge. Use clearly fictional fixtures for demonstration and retain their origin labels.

## Implemented analysis response (2026-10-31)

`POST /api/v1/analyze` exists (see [BACKEND](BACKEND.md) section 2a). Submit JSON `{kind, text}` or a multipart `file`. Display `risk_assessment.risk_level` (`high`, `medium`, `low`, `insufficient_evidence`) with `reasons`, `limitations` and `signals`; never label a result safe. Show `media.text` for uploads so extraction errors are visible, and keep model scores labelled uncalibrated. The call is synchronous: audio can take about a minute, so use a progress state until background jobs exist, and handle 413/415/422/429/503. CORS allows only `FRONTEND_ORIGIN`. The frontend is not yet connected to this endpoint.

## Background jobs (2026-10-31)

For audio, PDFs and any slow input, submit with `POST /api/v1/jobs` (send an `Idempotency-Key` so a retried click does not create a second job), then poll `GET /api/v1/jobs/{id}` every 1-2 seconds until `status` is `succeeded` or `failed`. Show `queued`, `running`, then the result (same shape as `/analyze`). A `failed` job carries a short error type; offer a retry that sends a new idempotency key. Keep `/analyze` for short pasted text.

## Authentication (2026-10-31)

All analysis routes need `Authorization: Bearer <token>`. Flow: `POST /api/v1/auth/login` (or `/auth/register` for the very first account) returns `{access_token, user: {username, role}}`; store the token, attach it to every call, and on any `401` clear it and go to the login page. `GET /auth/me` restores the session after a reload. `POST /auth/change-password` returns a fresh token (the old one stops working). Show the admin screen (`/auth/users`) only when `role` is `admin`; the server enforces it regardless. Handle `403` (not allowed), `409` (username taken), `429` (too many attempts) with plain messages. A job is visible only to its creator, so a `404` on a job id can mean "not yours". `GET /api/v1/jobs` returns the caller's history.

## Implemented frontend (2026-10-31)

Source: the owner's Trinetra Forensics frontend (MIT, same owner), used as the skeleton for the theme, shell, buttons, animations, cards, matrix-rain intro, hero and login pages, with all bank/CDR/IPDR features and the LLM copilot removed and Satark features added. Stack: Next.js 16, React 19, Tailwind 4, Radix-based UI kit, Framer Motion, Sonner toasts.

Flow and routes:

| Step | Route | What it does |
|---|---|---|
| Intro | `/` | Falling-character matrix intro, then the landing hero; "Analyse evidence" leads to sign-in. |
| Sign in | `/login`, `/signup` | Trinetra-style pages. `/signup` works only for the first account (admin) or when `AUTH_ALLOW_SIGNUP` is on. |
| Overview | `/dashboard` | Flip KPI cards, risk distribution bars, recent activity, from `GET /jobs`. |
| Ingestion | `/analyze` | Paste text (message, URL, email, transcript) or drop a file (PNG, JPG, PDF, EML, WAV, MP3). Submits a background job with an idempotency key, shows a radar loader with the real stage (queued, running), then the dossier. |
| Final output | `/history/[id]`, inline on `/analyze` | Risk rating (never "safe"), why (signals with source and strength), extracted indicators with copy, extracted text for files, model scores, reputation feed status, limitations, pipeline notes, job metadata. |
| History | `/history` | Filterable table of the caller's jobs (admins see all). |
| Admin | `/users` | Admin only: create investigators, disable or enable accounts. |
| Account | `/settings` | Change password, service status from `/health/ready`, sign out. |

API access: the browser calls same-origin `/api/v1/...`; `next.config.ts` rewrites it to `APP_BACKEND_URL` (build-time). The token is stored in `localStorage` and attached as a bearer token; a 401 clears it and returns to `/login`.

Not built (no backend support yet, so no placeholder screens): incidents, campaigns, entity search, reports/PDF export, the copilot, QR and live-page analysis.

### Branding (2026-10-31)

The logo pack is integrated: the lockup in the sidebar and landing hero, the stacked logo on login and sign-up, the mark in the header and the "analysing" loader, and the generated favicon, app icons and link-preview image. Theme accents (`--primary`, `--accent`, `--ring`, charts) and the matrix intro use the logo's teal-emerald. See [BRAND.md](BRAND.md).

