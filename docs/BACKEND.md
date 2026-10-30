# Backend Design

Continuation: [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md), [DELIVERY_PLAN.md](DELIVERY_PLAN.md), and [ML_TRAINING.md](ML_TRAINING.md). Bundle/resource locations are documented in [DATA_RESOURCES.md](DATA_RESOURCES.md).

## 1. Responsibilities

The backend owns validation, authorization, evidence metadata, analysis orchestration, entity resolution, risk assessment, investigation state, campaign correlation, search, audit records, and all external-provider adapters. The frontend must never connect directly to the database or provider APIs.

## 2. Current application layout

```text
backend/
├── app/
│   ├── api/
│   │   ├── router.py
│   │   └── routes/
│   │       └── health.py
│   ├── core/
│   │   └── config.py
│   ├── domain/
│   │   └── contracts.py
│   └── main.py
├── tests/
├── Dockerfile
└── requirements.txt
```

The current code provides application startup, configuration, health endpoints, and initial domain contracts. The modules below describe the target structure as functionality is added.

## 3. Target module boundaries

```text
app/
├── api/              HTTP routing, dependencies, error mapping
├── auth/             identity, roles, permissions, workspace scope
├── artifacts/        intake, metadata, hashing, storage coordination
├── analysis/         job orchestration and extraction outputs
├── entities/         normalization, resolution, aliases, relationships
├── risk/             signals, rules, assessments, explanations
├── incidents/        case workflow, notes, assignment, disposition
├── campaigns/        cross-incident correlation and confirmation
├── search/           exact, full-text, graph, and vector retrieval
├── copilot/          scoped retrieval, citations, answer policies
├── audit/            security and investigator action history
├── integrations/     provider-specific adapters
├── persistence/      repositories, transactions, database models
├── core/             config, logging, errors, telemetry
└── domain/           provider-independent types and invariants
```

API handlers should remain thin: authorize, validate, call an application service, and map its result. Domain rules belong in services or domain objects; SQL and provider SDK calls belong behind repositories and adapters.

## 4. API conventions

### Base paths

- Public application API: `/api/v1`
- Liveness: `/api/v1/health/live`
- Readiness: `/api/v1/health/ready`
- Generated API documentation: `/docs`

### Proposed resource routes

```text
POST   /api/v1/artifacts
GET    /api/v1/artifacts/{artifact_id}
GET    /api/v1/artifacts/{artifact_id}/observations
POST   /api/v1/artifacts/{artifact_id}/analysis-jobs
GET    /api/v1/analysis-jobs/{job_id}

GET    /api/v1/entities
GET    /api/v1/entities/{entity_id}
GET    /api/v1/entities/{entity_id}/relationships

GET    /api/v1/risk-assessments/{assessment_id}
POST   /api/v1/risk-assessments/{assessment_id}/reviews

POST   /api/v1/incidents
GET    /api/v1/incidents/{incident_id}
PATCH  /api/v1/incidents/{incident_id}
POST   /api/v1/incidents/{incident_id}/artifacts
POST   /api/v1/incidents/{incident_id}/notes

GET    /api/v1/campaigns
GET    /api/v1/campaigns/{campaign_id}
POST   /api/v1/campaigns/{campaign_id}/confirm

GET    /api/v1/search
POST   /api/v1/copilot/queries
```

These routes are design targets and must not be treated as implemented until they exist in the generated OpenAPI document.

## 5. Response and error shape

Collection responses should provide `items` and a continuation cursor. Errors should follow one stable structure:

```json
{
  "error": {
    "code": "artifact_unsupported_media_type",
    "message": "The submitted file type is not supported.",
    "correlation_id": "01J...",
    "details": {}
  }
}
```

Do not expose stack traces, SQL details, credentials, provider payloads, or sensitive evidence in errors.

## 6. Artifact ingestion contract

1. Authenticate and authorize the submitting user.
2. Validate declared and detected media type, size, and safe filename.
3. Stream the content while computing SHA-256; do not load large evidence fully into memory.
4. Run configured safety checks before making content available to processors.
5. Store the original evidence immutably and persist its provenance metadata.
6. Create an analysis job and return the artifact and job identifiers.
7. Make retries idempotent through a client idempotency key and content hash.

## 7. Analysis and risk services

- Extractors write observations, not final incident decisions.
- Normalizers convert observations to canonical indicator forms while preserving raw values.
- Entity resolution links observations to canonical entities with explicit confidence and method.
- The risk engine consumes versioned signals and emits a new immutable assessment.
- Reasons reference observations or intelligence records; a score without evidence is invalid.
- Analyst reviews create separate review/decision records.

## 8. Copilot boundary

The copilot service receives an authenticated scope such as an incident or campaign. It retrieves only records authorized for that scope, builds a bounded context, invokes an approved model adapter, validates citations, and returns claims with source references. It must not have unrestricted database or object-storage access.

## 9. Configuration

Configuration comes from environment variables or a deployment secret manager. Required startup settings must fail closed when missing. `.env.example` contains safe local examples only; real secrets must never be committed.

## 10. Backend completion checklist

- API schema and domain invariants are defined.
- Authorization and workspace scoping are enforced.
- Transaction and idempotency boundaries are explicit.
- Audit events cover material reads and writes.
- Unit and integration tests pass against PostgreSQL/pgvector.
- Failures are observable without logging sensitive evidence.
- OpenAPI and this document match implemented behavior.

## 11. Proposed classifier integration contract

Training finishes outside request handlers. Worker startup loads explicitly selected trusted bundles for URL, message, email, and transcript tasks and verifies checksums, label order, preprocessing/feature schema, dependency compatibility, and model version. Reuse ml/src feature logic rather than independently rewriting training and inference transformations. Initial scikit-learn bundles include vectorizers; E5-based classifiers also pin encoder/pooling/prefix/truncation/chunking configuration.

Use configurable read-only resource/model mounts; the API container cannot assume Windows host paths exist internally. No mount or environment setting described here is implemented yet. Do not serialize notebook state as the deployment interface or load untrusted model pickles from uploads.

Adapters should return task/label scores, selected class or review outcome, input coverage, model version, preprocessing version, timing, and safe failures. Rule observations and reputation matches carry their own evidence/snapshot references. Explanations must cite supported signals; feature associations do not prove criminal intent, and weighted risk is not automatically a calibrated probability.

Application flow: create Artifact and durable job -> return IDs -> worker preserves extraction provenance and runs applicable adapters -> transactionally persist observations, entities, assessment/reasons and model references -> frontend fetches job/results. The existing proposed POST artifacts ingestion flow can create its initial job; POST artifact analysis-jobs supports explicit reanalysis and must avoid duplicate initial jobs.

Job states remain queued/running/completed/failed/cancelled. For partial component failures, persist per-component completion/availability and coverage rather than silently declaring all analysis complete. Retries must not duplicate evidence/results. Keep prior assessments when models change. Missing models should fail required readiness or explicitly disable optional capabilities, not trigger undisclosed online downloads or fabricated safe outputs.

First acceptance path: a real message containing a URL is submitted, analyzed by selected saved bundles, persisted with evidence-backed reasons and versions, and retrieved after reload. Frontend/job state must reflect actual work. Add OCR/email adapters next, and speech only after gated-model access and runtime verification. No training is launched by evidence submission.
