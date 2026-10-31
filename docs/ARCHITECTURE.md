# System Architecture

> **Status note (2026-10-31)**: the pipeline described here is the design. Implemented so far: artifact intake as background jobs, classification, risk fusion, persisted assessments, authentication, audit log and evidence storage. Observations, entities, incidents and campaigns are not built. [BACKEND.md](BACKEND.md) section 2 and [DEPLOYMENT.md](DEPLOYMENT.md) describe what is implemented and verified today.

Current status and execution order: [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) and [DELIVERY_PLAN.md](DELIVERY_PLAN.md). Data and offline training design: [DATA_RESOURCES.md](DATA_RESOURCES.md) and [ML_TRAINING.md](ML_TRAINING.md).

## 1. Purpose

Satark-Forensics, also referred to as SFIC, transforms heterogeneous cyber-fraud evidence into linked and explainable intelligence. The architecture is designed around provenance, modular analysis, human review, and gradual enrichment rather than a single opaque fraud-classification result.

## 2. Architectural principles

1. **Evidence first:** Raw artifacts are immutable evidence references. Derived information is stored separately.
2. **Traceable conclusions:** Every observation, entity link, risk reason, incident, and campaign must be traceable to supporting evidence.
3. **Human oversight:** Automated scoring and copilot responses assist investigators; they do not silently close or confirm cases.
4. **Provider independence:** Domain contracts are not coupled to a specific AI, OCR, speech, or threat-intelligence provider.
5. **Asynchronous analysis:** Expensive extraction, enrichment, and correlation work should run outside request-response handlers.
6. **Secure by default:** Evidence access, exports, and analyst actions must be authenticated and auditable.

## 3. Logical architecture

```text
┌──────────────────────── Investigator Web Application ────────────────────────┐
│ Intake │ Search │ Artifact Viewer │ Entity Graph │ Incidents │ Campaigns │ AI │
└───────────────────────────────┬───────────────────────────────────────────────┘
                                │ HTTPS / JSON / streamed job events
┌───────────────────────────────▼───────────────────────────────────────────────┐
│                              FastAPI API                                      │
│ Auth │ Cases │ Artifacts │ Analysis │ Entities │ Risk │ Search │ Copilot      │
└───────────┬──────────────────────┬───────────────────────┬────────────────────┘
            │                      │                       │
            ▼                      ▼                       ▼
┌────────────────────┐  ┌──────────────────────┐  ┌────────────────────────────┐
│ PostgreSQL         │  │ Object Storage       │  │ Background Workers         │
│ metadata, links,   │  │ original files and   │  │ OCR, ASR, NLP, enrichment, │
│ audit, pgvector    │  │ derived media        │  │ scoring, correlation        │
└───────────┬────────┘  └──────────────────────┘  └──────────────┬─────────────┘
            │                                                    │
            └───────────────── trusted internal boundary ────────┘
                                                                 │
                                               ┌─────────────────▼─────────────┐
                                               │ External Intelligence        │
                                               │ URL/domain reputation, OCR,  │
                                               │ speech and approved AI APIs  │
                                               └───────────────────────────────┘
```

Object storage, workers, authentication, and external-provider adapters are target components; they are not yet present in the current repository skeleton.

## 4. Intelligence pipeline

```text
Ingest → Preserve → Extract → Normalize → Resolve → Score → Correlate → Review
```

1. **Artifact:** Original or referenced evidence such as a message, URL, email, screenshot, document, audio recording, or transaction record.
2. **Observation:** A derived fact such as a phone number, urgency phrase, impersonated brand, malicious redirect, transcript segment, or payment request.
3. **Entity:** A canonical real-world object resolved from one or more observations, such as an account, phone, email, domain, wallet, person, device, or organization.
4. **Risk assessment:** A versioned score and level with explicit reasons, model/rule provenance, and supporting evidence.
5. **Incident:** An investigator-managed case grouping related evidence, entities, assessments, notes, and decisions.
6. **Campaign:** A higher-level cluster of linked incidents and infrastructure that indicates coordinated or recurring fraud activity.

## 5. Bounded modules

- **Identity and access:** Users, roles, sessions, workspace boundaries, and permissions.
- **Evidence intake:** Upload, validation, hashing, source tracking, and chain-of-custody metadata.
- **Extraction:** OCR, speech-to-text, language identification, URL parsing, and structured indicator extraction.
- **Entity intelligence:** Normalization, deduplication, aliases, relationships, and entity resolution.
- **Risk engine:** Rules, model signals, confidence calibration, reasons, and assessment versioning.
- **Investigation:** Incidents, assignments, status, notes, labels, evidence review, and dispositions.
- **Campaign intelligence:** Cross-incident similarity, shared infrastructure, temporal patterns, and analyst confirmation.
- **Copilot:** Retrieval over authorized evidence, source citations, summaries, and investigator-guided queries.
- **Audit and governance:** Immutable action history, model/rule versions, exports, retention, and deletion controls.

## 6. Data ownership

PostgreSQL is the source of truth for structured metadata, links, workflow state, audit records, and embeddings. Binary evidence should be stored in an object store; the database stores its content hash, media metadata, storage key, and provenance. Search indexes or graph projections may be introduced later, but they must remain rebuildable from the primary records.

## 7. Processing model

- Synchronous API requests validate input, create records, and return stable identifiers.
- Analysis jobs transition through `queued`, `running`, `completed`, `failed`, or `cancelled` states.
- Each derived record stores the producing extractor, rule set, or model version.
- Failed enrichment never destroys accepted evidence and can be retried idempotently.
- Investigator overrides are recorded as new decisions rather than rewriting automated history.

## 8. Deployment shape

The local environment uses Docker Compose for the web app, API, and PostgreSQL/pgvector. Production deployment should separate stateless web/API processes, background workers, managed PostgreSQL, object storage, secrets, and observability. All external traffic must terminate through TLS and authenticated gateways.

## 9. Offline model development and online analysis boundary

Proposed training path: immutable resources -> audit/label mapping -> duplicate/domain/template groups -> frozen splits -> cross-validation/selection -> versioned saved bundle -> offline reload verification. It is independent of user submissions.

Proposed runtime path: intake/preserve -> text/OCR/transcript extraction -> language/URL normalization -> task classifiers and reputation lookup -> evidence-backed risk -> entity/similarity correlation -> persisted investigator review. Screenshot/email/audio adapters converge on shared text/URL processing. Preserve original text alongside translated/derived content.

E5-small initially provides frozen 384-dimensional vectors, not generated explanations or a chat copilot. Exact indicators and authorized pgvector retrieval supplement classification. Similarity proposes relationships; it does not confirm campaigns. Risk score, classifier probability, confidence, and human disposition must remain distinct concepts.

Models load from validated immutable versions; workers record version/checksum/preprocessing identity. Missing speech/translation weights or unavailable reputation feeds do not erase accepted evidence or become zero-risk signals. Queue, storage, inference adapters, and artifact mounts are target components, not present functionality.
