# Phase 03: inference backend and persistence

Status: largely implemented and verified (2026-10-31): jobs, persistence, authentication, audit and evidence storage run on the host and in Docker; separate artifact/observation/entity routes and a migration tool are not built. Requires evaluated saved bundles from Phase 02. Detailed contracts: [BACKEND](../BACKEND.md), [DATABASE_SCHEMA](../DATABASE_SCHEMA.md), [ARCHITECTURE](../ARCHITECTURE.md).

## Deliverables

- [ ] Migrations for the chosen scope. **Partial:** `analysis_jobs`, `users` and `audit_log` exist (created by `data/init.sql` and idempotently at startup); there is no migration tool, and no observation, entity, assessment or model-version tables.
- [x] Read-only model/resource paths. The registry's recorded paths (a Windows drive) are resolved relative to the registry's own folder, so the same registry works under `/resources` in the container; bundle checksums are verified when it loads and `/health/ready` reports the result.
- [x] Shared training/inference features and task adapters; model version and thresholds are recorded in each stored result.
- [x] Durable jobs, bounded retries of transient failures, idempotency keys, safe failures, restart recovery.
- [ ] The proposed artifact submission, reanalysis, observation and risk-result routes. **Replaced** by `POST/GET /api/v1/jobs`, which carry the same evidence-to-assessment flow; separate artifacts and observations remain future work.
- [x] Message/URL/email/transcript and file analysis with language ID, dated reputation status, evidence-linked reasons, persistence and retrievable results.
- [x] Rules, feed matches, classifier outputs, risk level and uncertainty stay distinct. A missing feed match is not safety evidence; scores are labelled uncalibrated.
- [x] Prior assessments are never overwritten (each submission is its own job) and analyzer failures stay visible with the evidence kept. Training never runs inside a request.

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
