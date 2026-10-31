# Database Schema

> **Status note (2026-10-31)**: tables that exist today are `analysis_jobs`, `users` and `audit_log` (created by `data/init.sql` and, idempotently, by the backend at startup). Everything else below is a migration design, not an existing table. There is no migration tool yet.

Model/data continuation: [ML_TRAINING.md](ML_TRAINING.md), [DATA_RESOURCES.md](DATA_RESOURCES.md), and [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md). The additions below remain migration designs, not existing tables.

## 1. Design goals

The schema must preserve original evidence, make every derived conclusion traceable, support investigation workflows, and enable both deterministic and similarity-based correlation. PostgreSQL is the system of record; pgvector augments search and does not replace relational links or provenance.

The current repository initializes the `vector` extension but does not yet create the application tables described below. This document is the target logical schema for migrations.

## 2. Conventions

- Primary keys: UUID
- Timestamps: timezone-aware UTC `timestamptz`
- Soft workflow state: explicit status fields and append-only history where decisions matter
- Flexible provider output: limited `jsonb` with a documented schema; core searchable fields remain typed columns
- Evidence integrity: SHA-256 content hash plus immutable storage key
- Multi-workspace isolation: `workspace_id` on all tenant-owned records
- Auditability: `created_at`, `created_by`, and version/provenance fields on derived records

## 3. Relationship overview

```text
workspaces ─┬─ users / memberships
            ├─ artifacts ──< observations >── entities
            │      └──────< analysis_jobs
            │
            ├─ risk_assessments ──< risk_reasons
            ├─ incidents ──< incident_artifacts
            │      ├──────< incident_entities
            │      ├──────< incident_notes
            │      └──────< incident_events
            ├─ campaigns ──< campaign_incidents
            │      └──────< campaign_entities
            └─ audit_events

entities ──< entity_relationships >── entities
```

## 4. Core tables

### `workspaces`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` | Primary key |
| `name` | `text` | Display name |
| `status` | `text` | active, suspended, archived |
| `created_at` | `timestamptz` | Creation time |

### `users`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` | Internal user identifier |
| `external_subject` | `text` | Unique identity-provider subject |
| `display_name` | `text` | User-facing name |
| `email` | `citext` | Optional normalized email |
| `status` | `text` | active, disabled |
| `created_at` | `timestamptz` | Creation time |

### `workspace_memberships`

| Column | Type | Notes |
|---|---|---|
| `workspace_id` | `uuid` | References workspaces |
| `user_id` | `uuid` | References users |
| `role` | `text` | administrator, lead, investigator, analyst, viewer |
| `created_at` | `timestamptz` | Membership time |

Unique key: `(workspace_id, user_id)`.

### `artifacts`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` | Primary key |
| `workspace_id` | `uuid` | Tenant boundary |
| `type` | `text` | message, url, email, screenshot, audio, document, transaction |
| `source` | `text` | Submission channel or source system |
| `original_filename` | `text` | Safe display name when applicable |
| `media_type` | `text` | Detected content type |
| `storage_key` | `text` | Immutable object reference; nullable for inline text |
| `content_text` | `text` | Inline text or safe extracted source content where policy allows |
| `sha256` | `char(64)` | Content integrity and deduplication |
| `size_bytes` | `bigint` | Original size |
| `language_code` | `text` | Detected/declared language |
| `source_timestamp` | `timestamptz` | Time represented by the evidence |
| `submitted_by` | `uuid` | References users |
| `created_at` | `timestamptz` | Ingestion time |

Index candidates: `(workspace_id, created_at desc)`, `(workspace_id, type)`, and `(workspace_id, sha256)`.

### `analysis_jobs`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` | Primary key |
| `workspace_id` | `uuid` | Tenant boundary |
| `artifact_id` | `uuid` | Evidence being processed |
| `job_type` | `text` | extraction, enrichment, embedding, scoring, correlation |
| `status` | `text` | queued, running, completed, failed, cancelled |
| `attempt_count` | `integer` | Retry count |
| `producer` | `text` | Worker/extractor identifier |
| `producer_version` | `text` | Reproducibility metadata |
| `error_code` | `text` | Safe machine-readable failure |
| `started_at` | `timestamptz` | Nullable |
| `completed_at` | `timestamptz` | Nullable |
| `created_at` | `timestamptz` | Queue time |

### `observations`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` | Primary key |
| `workspace_id` | `uuid` | Tenant boundary |
| `artifact_id` | `uuid` | Supporting evidence |
| `analysis_job_id` | `uuid` | Producing job |
| `kind` | `text` | phone, domain, urgency, transcript_segment, etc. |
| `raw_value` | `text` | Source-preserving value |
| `normalized_value` | `text` | Canonical searchable form |
| `confidence` | `numeric(5,4)` | Range 0 to 1 |
| `location` | `jsonb` | Page, timestamp, character span, or bounding box |
| `extractor` | `text` | Extractor/model/rule name |
| `extractor_version` | `text` | Producing version |
| `created_at` | `timestamptz` | Creation time |

Index candidates: `(artifact_id, kind)`, `(workspace_id, kind, normalized_value)`.

### `entities`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` | Primary key |
| `workspace_id` | `uuid` | Tenant boundary |
| `type` | `text` | person, account, phone, email, domain, wallet, organization, device |
| `canonical_value` | `text` | Normalized identity |
| `display_value` | `text` | Investigator-facing value |
| `status` | `text` | active, merged, dismissed |
| `merged_into_id` | `uuid` | Canonical entity after merge |
| `created_at` | `timestamptz` | Creation time |

Unique candidate: `(workspace_id, type, canonical_value)` for deterministic entity types.

### `observation_entities`

| Column | Type | Notes |
|---|---|---|
| `observation_id` | `uuid` | Supporting observation |
| `entity_id` | `uuid` | Resolved entity |
| `method` | `text` | exact, normalized, model, analyst |
| `confidence` | `numeric(5,4)` | Range 0 to 1 |
| `confirmed_by` | `uuid` | Nullable analyst reference |
| `created_at` | `timestamptz` | Creation time |

### `entity_relationships`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` | Primary key |
| `workspace_id` | `uuid` | Tenant boundary |
| `source_entity_id` | `uuid` | Origin entity |
| `target_entity_id` | `uuid` | Related entity |
| `relationship_type` | `text` | controls, paid_to, contacted, redirects_to, impersonates, etc. |
| `confidence` | `numeric(5,4)` | Range 0 to 1 |
| `status` | `text` | proposed, confirmed, rejected |
| `created_at` | `timestamptz` | Creation time |

Supporting evidence belongs in a join table such as `relationship_observations` rather than an opaque JSON list.

## 5. Risk tables

### `risk_assessments`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` | Primary key |
| `workspace_id` | `uuid` | Tenant boundary |
| `subject_type` | `text` | artifact, entity, incident, campaign |
| `subject_id` | `uuid` | Assessed record identifier |
| `score` | `numeric(5,4)` | Range 0 to 1 |
| `level` | `text` | low, medium, high, critical |
| `model_name` | `text` | Rule set or model |
| `model_version` | `text` | Reproducibility metadata |
| `supersedes_id` | `uuid` | Previous assessment, if any |
| `created_at` | `timestamptz` | Assessment time |

### `risk_reasons`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` | Primary key |
| `assessment_id` | `uuid` | Parent assessment |
| `code` | `text` | Stable reason code |
| `description` | `text` | Human-readable explanation |
| `weight` | `numeric` | Contribution to assessment |
| `observation_id` | `uuid` | Nullable supporting observation |
| `intelligence_ref` | `jsonb` | Optional approved external-intelligence reference |

### `assessment_reviews`

Stores analyst confirmation, correction, or override with reviewer, rationale, prior/new disposition, and timestamp. Reviews append to history and do not mutate the original automated output.

## 6. Investigation tables

### `incidents`

Core columns: `id`, `workspace_id`, `title`, `description`, `status`, `priority`, `assignee_id`, `disposition`, `created_by`, `created_at`, `updated_at`, and optional `closed_at`.

Join and child tables:

- `incident_artifacts(incident_id, artifact_id, added_by, created_at)`
- `incident_entities(incident_id, entity_id, relationship, added_by, created_at)`
- `incident_assessments(incident_id, assessment_id)`
- `incident_notes(id, incident_id, author_id, body, created_at, updated_at)`
- `incident_events(id, incident_id, event_type, actor_id, data, created_at)`

### `campaigns`

Core columns: `id`, `workspace_id`, `name`, `description`, `status`, `confidence`, `first_seen_at`, `last_seen_at`, `confirmed_by`, `confirmed_at`, `created_at`, and `updated_at`.

Join tables:

- `campaign_incidents(campaign_id, incident_id, confidence, reason, status)`
- `campaign_entities(campaign_id, entity_id, role, confidence)`

Proposed links remain distinguishable from analyst-confirmed links.

## 7. Embeddings and similarity

### `embeddings`

| Column | Type | Notes |
|---|---|---|
| `id` | `uuid` | Primary key |
| `workspace_id` | `uuid` | Tenant boundary |
| `subject_type` | `text` | artifact_text, observation, incident_summary, etc. |
| `subject_id` | `uuid` | Source record |
| `model_name` | `text` | Embedding model |
| `model_version` | `text` | Model/version identifier |
| `dimensions` | `integer` | Validates vector shape |
| `source_fingerprint` | `char(64)` | Hash of embedded content |
| `embedding` | `vector(n)` | Dimension fixed by migration/model table |
| `created_at` | `timestamptz` | Creation time |

Use an HNSW or IVFFlat index only after representative data and query patterns are measured. Filter by workspace and model before comparing vectors.

## 8. Audit table

### `audit_events`

Append-only fields should include `id`, `workspace_id`, `actor_type`, `actor_id`, `action`, `resource_type`, `resource_id`, `request_id`, safe `metadata`, `ip_address` where policy permits, and `created_at`. Evidence content, credentials, tokens, and raw provider prompts must not be copied into audit metadata.

## 9. Integrity requirements

- Confidence and score fields enforce values from 0 through 1.
- Relationship endpoints cannot reference the same entity unless the relationship explicitly permits self-links.
- Workspace IDs must match across all joined tenant-owned records.
- Deleting evidence is a governed workflow that removes or tombstones storage, indexes, derivatives, and references according to retention policy.
- Incident and campaign status transitions are validated by application rules and recorded as events.
- Merges retain redirect/history records so existing links do not silently break.

## 10. Migration order

1. Extensions and shared database functions
2. Workspaces, users, and memberships
3. Artifacts and analysis jobs
4. Observations and entities
5. Relationships and supporting-evidence joins
6. Risk assessments, reasons, and reviews
7. Incidents and investigation history
8. Campaigns and campaign links
9. Embeddings and measured vector indexes
10. Audit, retention, and row-level security policies

## 11. Proposed model provenance additions

At implementation time, add a model-version registry or an equivalent typed immutable reference containing task, name/version, bundle checksum/storage key, feature schema, label-mapping version, threshold/calibration version, training run, dataset/split fingerprints, environment, validation status, and creation time. A deployment selection should reference an immutable version and retain previous selections for rollback.

Analysis jobs and assessments should reference the producing model version; observations retain extractor versions. Component results should capture availability/coverage and safe failure state so optional ASR/translation/feed outages are distinguishable from benign results. Store feed snapshot timestamps and matched indicator provenance independently of classifier scores. Full model weights remain in artifact storage, not ordinary relational rows.

For the initial E5-small deployment, plan a 384-dimensional vector column/index with explicit model and source-text fingerprints. Do not compare vectors from different encoders or preprocessing versions just because dimensions match. Existing vector(n) notation above is a design placeholder until migration implementation; no embedding table currently exists.
