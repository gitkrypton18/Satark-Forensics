# Phase-by-phase continuation

Updated 2026-10-30, Asia/Calcutta. Begin with [PROJECT_CONTEXT](../PROJECT_CONTEXT.md) for the current state and [DELIVERY_PLAN](../DELIVERY_PLAN.md) for the user's latest deadline. **Finalize model artifacts tonight, Friday 2026-10-30; integrate on Saturday 2026-10-31; complete and verify the visible workflow on Sunday 2026-11-01.** These are targets, not guarantees or completed work.

1. [Phase 00: existing foundation and resources](PHASE_00_FOUNDATION_STATUS.md) — inspect what already exists; do not rebuild it.
2. [Phase 01: data audit and fixed splits](PHASE_01_DATA_AUDIT.md) — next implementation step, targeted tonight.
3. [Phase 02: train and finalize model bundles](PHASE_02_MODEL_FINALIZATION.md) — all classifier families targeted tonight.
4. [Phase 03: backend inference and persistence](PHASE_03_BACKEND_INTEGRATION.md) — Saturday integration target.
5. [Phase 04: frontend and multimodal workflow](PHASE_04_FRONTEND_MULTIMODAL.md) — Saturday/Sunday target.
6. [Phase 05: verification, demo, and follow-up](PHASE_05_VERIFICATION_HANDOFF.md) — Sunday acceptance and remaining gaps.

Phase numbers specify dependencies, not days. Data collection runs alongside development; optional access-gated models must not block otherwise viable baseline classifiers. Do not run Git commands without explicit user authorization.

## Status and updating rules

Phase 00 is a source-inspected snapshot with runtime limits. Phase 01's initial audit/splits and notebook 02a's verified redevelopment version are complete within scope. Phase 02 is active: first URL baseline was quality-rejected and revised training is running; other classifiers are unfinished. Phase 03 is partially implemented (synchronous analysis endpoint with risk fusion, verified on the Windows host 2026-10-31; persistence, jobs, authentication and container deployment remain open). Phases 04-05 remain planned. No selected finalized classifier or integrated application is claimed. Resume exact current state via [ML_PROGRESS](../ML_PROGRESS.md).

Check off a task only with evidence: run IDs, dataset/split hashes, model paths, metrics, reload results, tests, or visible application behaviour. Add a progress entry with date, completed deliverables, evidence, blockers, and exact next action to the relevant phase and update PROJECT_CONTEXT.md. A tick is not justified by a plan or downloaded file alone.

Detailed source-of-truth guides remain [resources](../DATA_RESOURCES.md), [training](../ML_TRAINING.md), [new/synthetic data](../DATA_COLLECTION.md), [backend](../BACKEND.md), [database](../DATABASE_SCHEMA.md), and [frontend integration](../FRONTEND_INTEGRATION.md).
