# Project continuation context

> **Status note (2026-10-31)**: this file is a running log that mixes earlier and later entries. When an older paragraph says a feature is "not implemented" or "planned", the latest dated entry at the end of the file and [BACKEND.md](BACKEND.md) section 2 and [DEPLOYMENT.md](DEPLOYMENT.md) describe what is implemented and verified today take precedence.

Latest user requirement: keep detection lightweight and responsive using classical TF-IDF/logistic/linear URL models; no heavy DL fraud algorithms in default inference. Channel/scenario boundaries and model mapping: [PHISHING_SCOPE.md](PHISHING_SCOPE.md). Prioritize bank/KYC/credential/payment phishing. This does not waive failed quality checks or complete the broader application.


## Authoritative scope correction — 2026-10-31

The user explicitly requires a full working phishing-focused project according to the problem statement. Judge examples are supplementary fixtures, never the product or a substitute for arbitrary-input inference. Preserve the broader PRD/TRD requirements: supported evidence intake, multilingual/media extraction, indicator provenance, separate model/rule/reputation signals, explainable assessments, persisted jobs/results, analyst investigation/correlation, and source-citing authorized retrieval. Completing model notebooks does not complete the application.

Immediate sequence remains: finish verified ML exports and general reusable Python pipelines first; then backend and frontend integration. Do not claim all phishing types, all languages, live reputation, email-authentication verification, campaign detection or production accuracy from the present classifier results. Classifiers are task-based, not dataset-specific, and inference must never train on an uploaded input or select a canned demo response. Missing components must return unavailable/partial/review status rather than an invented safe result.

Current verified result: URL run url_20261030T182659852602Z passed the predeclared research gate on 13,928 fresh-author domain-excluded records (accuracy 0.889934, macro-F1 0.889915, benign FPR 0.096783; protocol diagnostic zero flips). Four primary models plus six message heads have now passed fresh-process reload checks in notebook 06 cell 2. Overall application acceptance remains incomplete. Notebook 08 E5 offline retrieval pipeline completed; notebook 09 actual Tesseract image/PDF, MIME email, FFmpeg decoding and Whisper generation checks completed on fictional functional fixtures. These fixtures prove runtime operation, not broad media/language accuracy. See ML_PROGRESS.md for detailed evidence and historical failures.


Updated: 2026-10-31, Asia/Calcutta. This captures the resource/training conversation and the latest delivery priority for continuation in Codex, Antigravity, or Gemini.

## Latest lightweight ML handoff — 2026-10-31

The fast classical-ML checkpoint is verified: 96 tests pass; URL, message, email and transcript inference are saved; six message intent/social heads are saved; and `Resources/trained_models/pipeline_runtime_v002` passes a standalone smoke test. Warm resident-process medians are approximately 20 ms for URL/email/transcript and 137 ms for a message including all heads. The default text path loads neither PyTorch nor Transformers. A contextual email correction was stopped after one slow CPU fold and did not replace the accepted baseline; its partial run is not a final model. Natural Gujarati, authentic Indian-call/audio accuracy, calibrated fraud probabilities, and page/DNS/TLS/QR analysis remain evidence gaps. Proceed to backend integration after any explicit transcript selection/package audit; do not describe the current registry as production-accepted.

## Locations and constraints

- Application repository: `F:\HACKHATHONS\Satark-Forensics`.
- Datasets, downloaded pretrained weights, and large generated outputs: `F:\HACKHATHONS\Resources`.
- Keep the existing backend/frontend architecture and extend its contracts. Do not import code from unrelated projects.
- Do not run Git commands without explicit user authorization. A request to update docs does not authorize commits or pushes.
- Keep original resources immutable. Processed data, splits, caches, and our own trained models belong in separate new folders.
- Do not expose or store Hugging Face tokens in chat, docs, notebooks, or manifests. Model download needs read access, not write permissions.

## Verified current state

Current state (2026-10-31): the application is built on top of the ML layer. The backend provides authenticated job-based analysis, risk fusion, persisted assessments, an audit log and evidence storage; the frontend is the Trinetra-based interface; Docker images (backend, frontend) and a hardened compose file exist and were verified on Linux against the real model resources. Still not built: incidents, campaigns, similarity search, entity views, a migration tool. Earlier paragraphs in this section describe the state before this work (empty backend, frontend shell, no authentication) and are kept as history. See [BACKEND.md](BACKEND.md), [FRONTEND_INTEGRATION.md](FRONTEND_INTEGRATION.md) and [DEPLOYMENT.md](DEPLOYMENT.md).

Four trained primary models and six trained message heads now have saved metrics, labels, thresholds, pinned preprocessing, checksums and fresh-process reload evidence in Resources/trained_models/deployment_selection.json. Earlier URL failures remain rejected and preserved. Current selected URL run url_20261030T182659852602Z passed its predeclared research gate on the new URL-Phish author holdout. Message/email/transcript/head results and source limitations are in ML_PROGRESS.md and their model cards. Notebook 08 verifies the separate E5 encoder; notebooks 09/10 verify actual media extraction and generic inference. Notebook 11 verifies exact offline feed provenance and source-offset indicators. These results do not prove the full application or broad all-language phishing accuracy.

Compose currently defaults to host database port 5433. Prior project validation used 55433 because another application's database occupied 5433. Check current ports before starting services; do not stop or alter unrelated containers. Verified training interpreter: `F:\ANACONDA\python.exe`, base prefix `F:\ANACONDA`, Python 3.13.9, approximately 16 GB physical RAM. Installed PyTorch is CPU-only; CUDA is unavailable to this environment. Actual training and local inference have run in this interpreter. No base-environment upgrade was performed; scoped native media and notebook runtimes live under Resources/runtime.

## Resources and evidence limits

- Seven dataset packages, twenty data files, including eleven Zenodo email CSVs. Counts include existing train/validation/test files; packages and files are not independent sources.
- Mendeley ZIP supplied by the user was copied under the resource tree, CRC checked, extracted, and fully CSV parsed. Both CSVs and original archive remain present. Source ZIP SHA-256 matched the retained copy; no publisher checksum was available.
- Downloaded: PhiUSIIL, Mendeley, ScamShield, Hinglish, UCI SMS, Indian call text, Zenodo email data; OpenPhish, Tranco, PSL, IANA; E5-small, fastText; four OCR packs; three Noto families.
- Missing: PhishTank and URLhaus feeds. Earlier endpoints timed out; authentication may be needed. A timeout alone does not prove a source requires authentication.
- IndicBERT, IndicConformer and selected IndicTrans2 model pages require account login/acceptance of their access conditions. Their weights have not been downloaded. Do not bypass the gates or call empty folders complete.
- Dataset availability, archive CRC, file size, and locally computed hashes do not certify all labels, licensing provenance, model loadability, or deployment quality. Earlier assertions that all core resources were verified should be read within these limits.

## Decisions from the discussion

1. Train task-specific classifiers rather than one classifier over all files: URL, message, email, and transcript detection. Message intent and social-engineering heads are additional outputs supported by audited labels.
2. Start with CPU-practical classical baselines; compare message classification using frozen E5 embeddings. Fine-tune IndicBERT only if access, hardware, time, and measured value justify it.
3. Use immutable original data, source-aware normalization, duplicate/template grouping, fixed splits, grouped cross-validation, and untouched final tests. Do not concatenate datasets and randomly split afterward.
4. ScamShield includes UCI and Indian-call-derived examples. Hinglish data also derives English examples from UCI. Independence must be checked across all sources and published splits.
5. ScamShield `is_scam` groups general spam with scams. Preserve benign/spam/scam distinctions; publish label mappings rather than misrepresenting a spam score as fraud probability.
6. PhiUSIIL includes webpage-derived features. First URL model uses reproducible URL-only features available at inference. The filename and target-derived statistics must not leak into features.
7. Pretrained OCR, language detection, speech recognition, translation, and embeddings are separate components. Their download/install status and evaluation differ from classifier training.
8. Existing data is sufficient for initial baselines, not validated full-product claims. Add targeted Gujarati, benign-lookalike, screenshot, audio, and correlation evaluation sets. Synthetic examples supplement training and stress tests, not independent real-world evaluation.
9. Save complete versioned bundles, including preprocessing, labels, thresholds, evaluation, dataset/split fingerprints, environment, and limitations. Backend workers load these bundles; HTTP submissions do not retrain models.
10. Finish a real message-with-URL path through frontend, API, worker, persistence, explanations, and reloadable results. OCR/email/call adapters reuse the pipeline. Similarity alone cannot confirm a campaign.
11. Latest execution requirement: execute notebooks one code cell at a time, inspect and record each output before continuing, then run appropriate unit tests after each notebook. Do not use an unattended run-all as evidence of output review. Validate learned features/splits/models with relevant tests as they are implemented; environment tests are not classifier validation.

## Latest user priority: supersedes the earlier weekend distribution

The user is available Friday, Saturday, and Sunday, but explicitly corrected the plan: **all models should be finalized before tonight**, Friday 2026-10-30. Do not defer first model training to Saturday or assign all Friday only to auditing. See [DELIVERY_PLAN.md](DELIVERY_PLAN.md).

Model-ready delivery is a target, not a completed result or guaranteed production-quality claim. Gated pretrained components and missing independent benchmarks must remain visible blockers. Record provisional/failed/unavailable artifacts explicitly; do not relabel them finalized to meet a deadline.

## Exact next implementation action

The user resumed all dataset/model/pipeline work before backend integration. Notebook 07 conservative cleanup, supplementary fixtures and standalone runtime packaging are complete and verified; final full suite passed 76 tests. Continue the actual quality corrections in trained_models/acceptance_gaps.json: benign warning/email/call false positives, scam-versus-spam confusion and unvalidated/missed Gujarati. Complete language-ID runtime and broader assessment/explanation coverage with independent-data planning. Do not stop at the demo or call the product accepted. Audit against PRODUCT_COMPLETION.md before backend integration. Exact live handles and partial work belong in ML_PROGRESS.md, not copied into a stale plan.

Current processed data version is **source_balanced_20261030T181943264833Z**. Use processed/LATEST.json and its verified manifest; unchanged text payloads retain their immutable earlier paths. It includes sampled research/non-commercial DeepURLBench development records, with all previously scored benchmark domains and all URL-Phish author domains excluded. The new author test has now been scored and must not become an untouched final test for tuned revisions. Historical data/splits/failed models are provenance, not active selections.

Notebook execution remains strictly one code cell at a time with inspected, saved outputs, followed by relevant tests. The latest full suite passed 76 tests, including a regression for a punctuation bug found in notebook 11. Generic operator inference uses src.analyze_local with saved classifiers, local OCR/PDF/MIME/Whisper extraction, candidate indicators and exact OpenPhish snapshot lookup. No inference request retrains or reads canned demo predictions. PhishTank/URLhaus are unavailable, snapshot freshness is unknown, fastText runtime is missing, and gated Indic weights remain unavailable. Gujarati classification and authentic call/media performance need independent data; actual functional fixtures already expose classification errors and must remain visible.

Phase checklists: [phases/README.md](phases/README.md). Full product acceptance: [PRODUCT_COMPLETION.md](PRODUCT_COMPLETION.md). Source/training/metrics/history: [ML_PROGRESS.md](ML_PROGRESS.md). No Git commands were used. Completing these inference artifacts is not backend/UI, persistence, risk-fusion, incident or campaign completion.

## Status 2026-10-31: backend integration

Backend runs the existing `ml/src` pipeline through `POST /api/v1/analyze` (text, URL, png/jpg, pdf, eml, wav/mp3) with risk fusion and explanations. Verified: 37 backend tests, 96 ML tests, real PostgreSQL readiness 200, real PNG/PDF/EML/WAV requests 200 (synthetic wiring samples only). Not done: persistence, background jobs (audio took about 59 s synchronously), authentication, portable registry paths for Docker, frontend upload/results page. The benign-OTP false positive is unresolved and deliberately not tuned away; fusion caps text-only agreement at `medium`. Next: background jobs and persistence, frontend, Docker registry paths, authentication, then hard-negative OTP/bank/delivery/government data kept out of training until a test protocol is chosen.

## Status 2026-10-31 (later): background jobs

Background jobs are implemented and verified: `POST /api/v1/jobs` and `GET /api/v1/jobs/{id}` with PostgreSQL state, idempotency keys, bounded retries, crash recovery, and SHA-256-named original uploads. 51 backend tests (including real PostgreSQL) and 96 ML tests pass; a live text job and WAV job both succeeded. The upload-size check now refuses an announced oversize body before parsing. Still open: authentication, artifact/entity/incident persistence, evidence retention, multi-worker leases, container-portable registry paths, and the frontend (basic Analyse page exists; the Trinetra-style interface is next). See [BACKEND](BACKEND.md) section 2b.

## Status 2026-10-31 (later): authentication

Backend authentication is implemented and verified: PostgreSQL users with roles (`admin`, `analyst`), PBKDF2 password hashes, HS256 bearer tokens revocable through `token_version`, login throttling, sign-up closed after the first admin, and per-user job ownership with a job history route. 66 backend tests (including real PostgreSQL) pass and a live run confirmed 401 without a token, role limits, job isolation between users, and token revocation on password change. A deployment guide now exists: [DEPLOYMENT.md](DEPLOYMENT.md). Decisions: the frontend will follow the Trinetra look (the owner allows reusing that MIT project's code) with a Trinetra-style login. Next: the frontend (login, protected shell, analyse and results pages), then Linux-portable model paths and OCR/ffmpeg for deployment.

## Status 2026-10-31 (later): frontend

The frontend is now the Trinetra Forensics interface (owner-permitted reuse) adapted to Satark: matrix intro, landing, login, overview, evidence ingestion, result dossier, case history, admin investigators and settings. It talks to the backend through a same-origin Next.js `/api` proxy (`APP_BACKEND_URL`, build-time). Verified: type-check, production build, and a real-browser run (first-account registration as admin, protected routes, user creation, text ingestion to a High-risk dossier, history and detail). Not verified: browser file upload, mobile layout, accessibility. Removed from the Trinetra skeleton because Satark has no backend for them: network graph, fused transactions, anomalies, timeline, reports, entity search and the LLM copilot. Next: Linux-portable model paths and OCR/ffmpeg for deployment, evidence retention, incidents and campaigns.

## Status 2026-10-31 (final hardening pass)

Every item in the earlier "not done" lists that engineering can resolve is resolved: the Linux container loads the real models and runs every input type (registry paths resolved relative to the registry; system tesseract/ffmpeg and in-process fastText off Windows; Windows programs never run elsewhere); the images are multi-stage, non-root and health-checked; compose binds to loopback and requires secrets; sessions are HTTP-only cookies with a CSRF header instead of `localStorage` tokens; there is an audit log, an evidence preview endpoint and optional retention; the layout is responsive and accessible; `deploy/` holds an nginx config (tested with `nginx -t` on 1.24) and a backup script (backup and restore tested); `.gitattributes` pins LF so hash-pinned model sources cannot drift; the README, smoke checklist and documentation status notes were rewritten. Tests: backend 88 passed with PostgreSQL and the real resources, 82 passed and 6 skipped in a fresh environment; ML 101 passed with resources, 93 passed and 8 skipped without.

Still open, and not solvable by code alone: independent datasets (natural Gujarati, authentic scam-call audio, hard-negative OTP/bank/delivery/government messages, pure phishing-email labels), calibration, QR-code extraction, live page/DNS/TLS checks and email authentication checks. Still unbuilt product features: artifacts as separate records, incidents, campaigns, similarity search, entity views, analyst decisions, a migration tool, S3 storage, multi-process lockout and job lease. Not yet done: a run on the real Hostinger server.
