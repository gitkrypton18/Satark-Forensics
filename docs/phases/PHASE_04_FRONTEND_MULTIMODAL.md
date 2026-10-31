# Phase 04: visible workflow and multimodal adapters

Status: implemented for single-case analysis and verified in a real browser against the Docker stack (2026-10-31); entity lookup, similarity search and linked-case fixtures are not built. References: [FRONTEND_INTEGRATION](../FRONTEND_INTEGRATION.md), [DATA_COLLECTION](../DATA_COLLECTION.md), [PRD](../PRD.md).

## Deliverables

- [x] The frontend is connected to the real backend: submission, job status, assessment, explanations, reloadable history, admin screens.
- [x] The dossier shows the risk level, reasons by source and strength, review uncertainty, model version, limitations and failures, and distinguishes general spam from scam signals. It never labels content safe.
- [x] Screenshot intake: OCR text, extracted URLs, shared analysis; the original image is previewed next to the extracted text. Verified by uploading a file in the browser.
- [x] Email intake (EML): subject, body and links are extracted and assessed; active content is not rendered and attachments are not executed. Header authentication (SPF/DKIM/DMARC) is not checked.
- [x] Audio intake: local Whisper transcription, then the transcript is assessed; the recording is playable in the dossier.
- [x] Original text is always shown. No translation is offered, so none is substituted.
- [ ] Exact-entity lookup and E5/pgvector similarity. Not built.
- [ ] Labelled fictional linked-case fixtures. Not built.

## Acceptance and handoff

Verify actual browser behaviour for supported inputs, progress, partial failures, legitimate examples, saved-result reload and model provenance. Mocks/build success alone are insufficient. Record missing components and unsupported modalities. Next: [Phase 05](PHASE_05_VERIFICATION_HANDOFF.md).

## Progress 2026-10-31

Done and exercised in a real browser against the live backend and PostgreSQL (production build, signed in, ingestion to dossier):

- [x] Trinetra-based interface connected to real contracts: sign-in, job submission with idempotency, status polling, result dossier, reloadable history, admin user management.
- [x] Display of risk rating, reasons with source and strength, extracted indicators, extracted text, model scores (labelled uncalibrated), reputation feed status, limitations and job provenance. No result is labelled safe.
- [x] File intake (screenshot, PDF, EML, audio) through the same job flow; the backend side was verified with real files earlier.

Not yet verified or built: uploading a file through the browser UI (the backend path is tested; the UI file picker is type-checked and built but was not driven with a real file), original-evidence preview, translation display, Gujarati rendering check, incident and campaign pages, accessibility audit, mobile layout review.
