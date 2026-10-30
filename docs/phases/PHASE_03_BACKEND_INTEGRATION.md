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
