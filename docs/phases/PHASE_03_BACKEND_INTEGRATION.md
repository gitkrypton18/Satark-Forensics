# Phase 03: inference backend and persistence

Status: planned. Saturday 2026-10-31 target; requires evaluated saved bundles from Phase 02. Detailed contracts: [BACKEND](../BACKEND.md), [DATABASE_SCHEMA](../DATABASE_SCHEMA.md), [ARCHITECTURE](../ARCHITECTURE.md).

## Deliverables

- [ ] Implement migrations for the chosen evidence/job/observation/entity/assessment/model-version/audit scope; current init.sql has only pgvector initialization.
- [ ] Configure read-only model/resource paths or mounts; Windows host paths must map to actual container paths. Verify trusted bundle checksums and runtime compatibility at worker startup.
- [ ] Use shared training/inference features and task adapters; record model/preprocessing/threshold versions and label definitions.
- [ ] Implement durable jobs, bounded retries, idempotency, safe failures and per-component availability. Queue technology remains an implementation choice.
- [ ] Implement proposed artifact submission, explicit reanalysis-job creation, job status, observation and risk-result retrieval routes under /api/v1. Initial ingestion/job creation must not duplicate explicit reanalysis jobs.
- [ ] Run message/URL analysis plus language ID, dated reputation lookups, evidence-linked reasons, persistence and retrievable versions.
- [ ] Keep rules, feed matches, classifier probabilities, risk severity and uncertainty distinct. Missing feed matches are not safety evidence; arbitrary risk weights are not calibrated probabilities.
- [ ] Preserve prior assessments when models change and keep analyzer failures visible without losing evidence. Training never runs inside submission requests.

## Acceptance and handoff

A real submitted message containing a URL produces a persisted job and assessment using selected bundle versions; results are retrievable after reload and failures are retryable without duplicate evidence. Test appropriate database/API/authorization paths before calling the feature complete. Do not infer live functionality from proposed API docs. Next: [Phase 04](PHASE_04_FRONTEND_MULTIMODAL.md).

## Progress 2026-10-31 (partial; no Phase 03 acceptance claimed)

Done with evidence (37 backend tests, 96 ML tests, real PostgreSQL readiness 200, live PNG/PDF/EML/WAV API 200 with synthetic samples):

- [x] Read-only model/resource path configured via `ML_RESOURCES_DIR`; a request cannot override it (test_security). Bundle checksums are verified by the existing `CachedExecutor` at load; registry load is part of `/health/ready`.
- [x] Message/URL/email/transcript/media analysis through `src.analyze_local` with language ID and OpenPhish snapshot status, via a synchronous `POST /api/v1/analyze` (a simplified research endpoint, not the artifact/job routes above).
- [x] Deterministic evidence-linked reasons and limitations (`risk_fusion.py`); rules, feed matches and classifier outputs stay distinct; a missing feed match is not safety; no calibrated probability claimed.
- [x] Environment-only database credentials, restricted CORS, rate limit, upload type/size limits.

Still open: migrations/persistence, durable jobs/retries/idempotency, artifact/job/observation/assessment routes, authentication/authorization, portable registry paths for containers (the registry holds absolute `F:\` bundle paths), distributed rate limiting, preserved assessments across model versions, UI-to-persistence tests. Next action: background job processing with persisted results, then the frontend.

## Progress 2026-10-31 (jobs)

- [x] Durable background jobs with persisted results, idempotency, bounded retries of transient failures, atomic claim, and startup recovery of interrupted jobs (test_jobs, including a lifecycle test on real PostgreSQL).
- [x] Safe failures: a failed job keeps its record and a short error type; bad input is not retried.
- [x] Original uploads for file jobs are stored by SHA-256 outside the web root.
- [x] Job creation and status routes under `/api/v1/jobs`; a declared oversize body is refused before parsing.

Still open: artifact/observation/entity/assessment routes and tables, authentication/authorization, retention policy for stored evidence, a worker lease for more than one API process, container-portable registry paths. Phase 03 is not accepted.

## Progress 2026-10-31 (authentication)

- [x] Users table, password hashing, bearer tokens with server-side revocation, roles, login throttling, first-admin bootstrap, admin user management.
- [x] Analysis and job routes require authentication; jobs are scoped to their creator (admins see all); `GET /jobs` history.
- [x] Tests: 66 backend tests including real PostgreSQL; live end-to-end run.

Still open: artifact/entity/incident tables and routes, audit log, refresh tokens or cookie sessions if wanted, multi-process throttling, retention policy for evidence, portable registry paths.
