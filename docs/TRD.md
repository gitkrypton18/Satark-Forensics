# Technical Requirements Document

ML continuation references: [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md), [DATA_RESOURCES.md](DATA_RESOURCES.md), [ML_TRAINING.md](ML_TRAINING.md), [DATA_COLLECTION.md](DATA_COLLECTION.md), and [DELIVERY_PLAN.md](DELIVERY_PLAN.md).

## 1. Scope

This document defines the engineering requirements for the Satark-Forensics platform. It covers the API, web application, persistence, analysis pipeline, security, operations, and quality expectations needed to implement the product described in `PRD.md`.

## 2. Baseline technology

- Python 3.13 and FastAPI for HTTP APIs and domain services
- Next.js 16, React 19, and TypeScript for the web application
- PostgreSQL 17 with pgvector for structured data and similarity search
- Docker Compose for local service orchestration
- JSON over versioned REST endpoints; Server-Sent Events or WebSockets may be added for job progress

New dependencies require a clear owner, security review, and operational justification.

## 3. System requirements

### API

- All application routes are versioned under `/api/v1`.
- Request and response bodies use explicit schemas.
- Validation failures return a consistent error envelope with a machine-readable code and correlation ID.
- Create operations support idempotency where duplicate submission would be harmful.
- Pagination uses stable cursors for high-volume evidence and search collections.
- OpenAPI documentation is generated from the implemented contracts.

### Analysis jobs

- Long-running OCR, transcription, enrichment, embedding, scoring, and correlation execute asynchronously.
- Jobs are durable, retryable, idempotent, and observable.
- Job outputs record producer name, version, configuration fingerprint, timing, and failure details.
- A partial provider outage must not make accepted evidence inaccessible.

### Data

- UUIDs are used for externally exposed identifiers.
- Timestamps are timezone-aware UTC values.
- Binary evidence is referenced by immutable storage keys and SHA-256 hashes.
- Derived records never overwrite raw evidence.
- Embeddings include model name, version, dimensions, and source-text fingerprint.
- Schema changes use reviewed forward migrations and documented rollback or recovery procedures.

### Search and correlation

- Exact indicator lookup and relational filters are primary paths.
- Full-text and vector similarity supplement, but do not replace, deterministic matching.
- Relationship confidence and supporting observations are stored explicitly.
- Correlation results must be reproducible from versioned inputs and algorithms.

## 4. Security requirements

- Use an external identity provider or securely implemented authentication; never trust client-supplied identity fields.
- Enforce role and resource authorization in backend services, not only in the UI.
- Encrypt traffic in transit and evidence/storage at rest in deployed environments.
- Store secrets outside source control and rotate them through the deployment secret manager.
- Validate media type, extension, size, archive contents, and malware status before processing uploads.
- Apply SSRF protections before fetching user-submitted URLs.
- Sanitize rendered evidence and never execute artifact HTML, scripts, macros, or active content.
- Redact sensitive evidence from logs, traces, analytics, and provider prompts.
- Audit evidence access, export, analyst overrides, permission changes, and administrative actions.
- Apply retention and deletion rules to database records, object storage, indexes, caches, and backups.

## 5. Privacy and AI requirements

- Send evidence to external AI or intelligence providers only through approved adapters and policy checks.
- Keep provider requests scoped to the minimum required evidence.
- Record model/provider/version metadata for every AI-derived result.
- Treat generated output as untrusted data and validate it before persistence or display.
- Copilot answers must retrieve from authorized records, cite sources, and label inference and uncertainty.
- Automated risk must not trigger irreversible external action without explicit authorized review.

## 6. Performance targets

Targets apply under the agreed reference load and exclude external provider latency unless stated otherwise.

- Health endpoints: p95 below 250 ms.
- Standard metadata reads: p95 below 500 ms.
- Filtered search: p95 below 2 seconds for the supported dataset size.
- Artifact submission acknowledgement: below 2 seconds after the upload is safely accepted.
- Job progress visible to the client within 5 seconds of a state change.
- No synchronous API request should wait for full OCR, transcription, embedding, or campaign correlation.

## 7. Reliability requirements

- API and worker instances are stateless and horizontally replaceable.
- Database writes use transactions around each consistency boundary.
- Workers use bounded retries, exponential backoff, and dead-letter handling.
- Readiness checks verify required dependencies; liveness checks verify process health only.
- Graceful shutdown stops accepting work and safely releases or returns active jobs.
- Backup restoration and evidence-recovery procedures are tested, not only documented.

## 8. Observability requirements

- Emit structured logs with timestamp, service, severity, correlation ID, and safe contextual identifiers.
- Collect API latency, error rate, queue depth, job duration, provider failures, and database health metrics.
- Trace requests across API, workers, database, storage, and provider adapters where practical.
- Alerts distinguish user errors, code failures, dependency outages, and security events.
- Evidence content and credentials must never be included in routine telemetry.

## 9. Testing requirements

- Unit tests cover domain validation, normalization, scoring logic, and authorization rules.
- Contract tests keep frontend clients aligned with OpenAPI schemas.
- Integration tests use real PostgreSQL/pgvector for persistence and vector behavior.
- End-to-end tests cover intake, analysis status, incident creation, evidence review, and campaign confirmation.
- Security tests cover upload handling, SSRF, injection, authorization boundaries, and unsafe rendering.
- Migration tests prove that supported upgrade paths preserve existing records.

## 10. Delivery gates

A feature is complete only when its implementation, schema migration, API contract, authorization, audit behavior, tests, operational signals, and relevant documentation are delivered together.

## 11. Model development and artifact requirements

- Preserve raw resources at the configured external resource root. Training code/notebooks belong under the proposed repository ml/ workspace; processed data, splits, embedding caches, experiments, and trained artifacts remain outside application source.
- Freeze versioned source/group-aware splits before fitting preprocessing. Default to five-fold grouped validation for practical baselines, with documented exceptions for rare classes and expensive fine-tuning. Keep final tests outside tuning.
- Reuse training preprocessing in inference. Exclude unavailable webpage features from the initial URL model and prevent labels/source IDs/annotated target metadata from entering predictors.
- Audit cross-source overlap, spam-versus-fraud semantics, malformed email records, and synthetic provenance. Generated translations/paraphrases remain with their parent partition.
- Export complete model bundles with compatible environment, exact labels, thresholds, preprocessing, metrics, source/split fingerprints, and checksums. Offline reload and prediction consistency are required before integration.
- Inference consumes approved versioned artifacts, never an interactive notebook or an on-request training run. Read-only mounted/configured model paths and model selection are deployment requirements; their environment variable names are not implemented yet.
- Record model, extractor, rule, and feed-snapshot provenance separately. Missing/failed components yield explicit unavailable/partial results, not safe classifications. E5 vectors require model revision/dimension and preprocessing fingerprints.
- Tonight's deadline selects a bounded set of baselines, not a waiver of data validation or independent evaluation. Missing gated speech/translation weights and unevaluated Gujarati/media performance remain visible limitations.
