# Phase 04: visible workflow and multimodal adapters

Status: planned. Saturday/Sunday 2026-10-31 to 2026-11-01 targets. References: [FRONTEND_INTEGRATION](../FRONTEND_INTEGRATION.md), [DATA_COLLECTION](../DATA_COLLECTION.md), [PRD](../PRD.md).

## Deliverables

- [ ] Connect the existing frontend shell to real backend contracts: submission, job status, observations, assessment, explanations and reloadable history.
- [ ] Display original evidence, class/category, risk severity, review uncertainty, model version, coverage, failures and source references; distinguish general spam from fraud.
- [ ] Add screenshot intake -> Tesseract -> extracted text/URLs -> shared analysis. Keep original image, extraction provenance and errors visible.
- [ ] Add email intake -> subject/body/header/URL extraction -> appropriate classifiers and evidence. Do not render active artifact HTML.
- [ ] Add audio intake -> pretrained ASR -> transcript -> shared analysis only if approved weights/runtime are available. Otherwise expose transcript-text support and audio unavailability clearly.
- [ ] Keep original text alongside any optional translation. Never silently replace missing translation/ASR with invented output.
- [ ] Add scoped exact-entity lookup and E5/pgvector similarity with versioned 384-dimensional embeddings. Similarity proposes related evidence; analyst review confirms campaign relationships.
- [ ] Prepare labelled fictional linked-case fixtures and media references under the collection policy; do not claim these represent real investigations.

## Acceptance and handoff

Verify actual browser behaviour for supported inputs, progress, partial failures, legitimate examples, saved-result reload and model provenance. Mocks/build success alone are insufficient. Record missing components and unsupported modalities. Next: [Phase 05](PHASE_05_VERIFICATION_HANDOFF.md).

## Progress 2026-10-31

Done and exercised in a real browser against the live backend and PostgreSQL (production build, signed in, ingestion to dossier):

- [x] Trinetra-based interface connected to real contracts: sign-in, job submission with idempotency, status polling, result dossier, reloadable history, admin user management.
- [x] Display of risk rating, reasons with source and strength, extracted indicators, extracted text, model scores (labelled uncalibrated), reputation feed status, limitations and job provenance. No result is labelled safe.
- [x] File intake (screenshot, PDF, EML, audio) through the same job flow; the backend side was verified with real files earlier.

Not yet verified or built: uploading a file through the browser UI (the backend path is tested; the UI file picker is type-checked and built but was not driven with a real file), original-evidence preview, translation display, Gujarati rendering check, incident and campaign pages, accessibility audit, mobile layout review.
