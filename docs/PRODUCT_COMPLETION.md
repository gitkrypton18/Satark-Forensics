# Working-product acceptance

> **Status note (2026-10-31)**: the sections at the end of this file record what has been built since. The list of required capabilities below is the target; the backend, jobs, authentication, audit log, evidence preview and frontend are done, while incidents, campaigns, similarity search, entity views and broader validation are not.

The product goal is the phishing-focused investigation platform described in PRD.md and TRD.md. A demonstration pack only exercises the product. It does not narrow scope, establish general accuracy, or replace support for arbitrary operator inputs.

## Current ML implementation

Four task classifiers cover URL strings, messages, email text and call transcripts. Six additional heads provide twelve message intents and five social-engineering flags. Saved models use the same preprocessing and thresholds as training and have passed fresh-process reload checks. Local media adapters extract screenshot text, PDF text/OCR, MIME email and Whisper audio transcripts for these classifiers. The E5 encoder produces offline retrieval embeddings. Classifier scores are uncalibrated; source/task/language limits remain attached.

## Requirements still needed for the complete application

- Real user intake through API/UI, input validation and preserved original evidence with hashes/provenance.
- Durable background analysis jobs, persistent findings/results, retries, partial errors and reloadable progress.
- Complete indicator extraction and source-linked explanations with model, rule and reputation signals kept distinguishable. Current general runner already extracts source-offset URL/email/Indian-phone/selected-UPI candidates and performs checksum-verified exact OpenPhish snapshot lookup; broader extraction, rules and risk fusion remain incomplete.
- Fresh threat-feed snapshots with verified capture timestamps/coverage and explicit unavailable/stale status. Current OpenPhish lookup preserves its hash/source and unknown freshness, with PhishTank/URLhaus explicitly unavailable; absence from a feed never establishes safety.
- Email-specific header/attachment observations; SPF/DKIM cannot be inferred as verified merely from text or attacker-supplied headers.
- Incident review, exact entity links, evidence timelines and analyst decisions with authorization/auditing.
- Retrieval/similarity and proposed correlations with evidence references; similarity alone cannot confirm campaigns.
- Authorized source-citing copilot behavior if included in the release, using actual accessible records and explicit unsupported answers.
- Full UI-to-persistence tests, restart/retry checks, representative benign/scam inputs and independent media/language evaluation.

## Coverage and additional data

Current intent labels: Bank Account Freeze, Courier Scam, Electricity Disconnection, Fake KYC, General Spam / Telemarketing, Legitimate / Benign, Loan Scam, Lottery / Prize, OTP / Credential Theft, Telegram Job, Traffic e-Challan, UPI Fraud. Unsupported scenarios cannot be claimed learned merely by adding a rule or a synthetic example. Real independent Gujarati benign/scam messages, rare-intent examples, authentic consented call audio/transcripts, representative screenshots and pure phishing-versus-legitimate email labels are still required for broad performance claims. Synthetic data must retain provenance/parent grouping and cannot replace independent testing.

## Release evidence

For every requirement, retain an actual input, produced result and source/version references, plus relevant tests. A green model reload, fictional example, generated folder, API status code or successful build is insufficient evidence for the whole product. Backend integration follows the completed reusable ML pipeline milestone; no completion claim should erase unfinished application requirements.

## Backend integration status (2026-10-31)

Implemented and tested on the Windows host: a synchronous `POST /api/v1/analyze` over the saved pipeline for text, URL, image, PDF, EML and audio inputs; fixed trusted model root; upload/size/rate/CORS protections; database and registry readiness; deterministic risk fusion with reasons and limitations and no "safe" level. Still required from the list above: persisted evidence and jobs, authentication, frontend intake/results, container-portable registry, incident/review workflow, and independent accuracy evidence. Integration tests used synthetic samples and demonstrate wiring only.

## Backend jobs status (2026-10-31)

Added to the integration above: background analysis jobs with persisted results, idempotent submission, retries and crash recovery, and hash-named original evidence for file jobs. Verified with 51 backend tests (including real PostgreSQL), 96 ML tests, and a live text and audio job. Still required: authentication, persisted artifacts/entities/incidents, retention policy, the investigator frontend, and independent accuracy evidence.

## Authentication status (2026-10-31)

Backend authentication and authorization (roles, revocable tokens, throttling, per-user job ownership) are implemented and tested. Still required: the login/UI, an audit log of analyst actions, persisted artifacts/entities/incidents, and an evidence retention policy.

## Final hardening status (2026-10-31)

Added since the earlier notes: cookie sessions with CSRF protection, an audit log, original-evidence preview, optional retention, Linux-portable model loading, production images and compose file, an nginx configuration and backup script, responsive and accessible UI. Verified in Docker with the real models and in a real browser (file upload, evidence preview, audit log, phone layout). Still required for the full product: incidents, campaigns, similarity search, entity views and analyst decisions; independent validation data; and the open model-quality items listed in the README.
