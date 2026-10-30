# Phase 00: existing foundation and resource status

Status: initial inspected snapshot as of 2026-10-30; subsequent environment notebook execution is recorded in [ENVIRONMENT_CHECK.md](../ENVIRONMENT_CHECK.md). The missing-notebook statement below describes the initial inspection and is superseded for notebook 00 only. Read [context](../PROJECT_CONTEXT.md) and [resource inventory](../DATA_RESOURCES.md).

## Already present

- FastAPI application, configuration, health routing, domain contracts, and initial tests.
- Next.js/TypeScript shell and Docker Compose configuration.
- PostgreSQL initialization of the vector extension. Domain tables remain design targets.
- Resource root `F:\HACKHATHONS\Resources`: seven dataset packages/twenty data files; exact tree and schemas are in DATA_RESOURCES.md.
- PhiUSIIL, Mendeley (user ZIP imported and CRC checked), ScamShield, Hinglish, UCI SMS, Indian call text, eleven Zenodo email CSVs.
- Downloaded E5-small and fastText; eng/hin/guj/osd OCR data; Noto Latin/Devanagari/Gujarati fonts; OpenPhish/Tranco/PSL/IANA snapshots.
- Acquisition manifests, local SHA-256 index, and Mendeley integrity report.

## Missing or unverified

- No training notebooks or own trained classifier bundles were found in the inspected locations.
- No application-table migrations, durable jobs, inference workers, analysis APIs, or real frontend analysis flow exist yet.
- IndicBERT, IndicConformer, and selected IndicTrans2 weights require account access acceptance and are missing. Download needs read access, not a write token. Never place tokens in docs/chat.
- PhishTank/URLhaus feeds are absent following earlier access/time-out failures. Do not infer safety from missing matches.
- Hardware, offline model loading, OCR executable, and inference dependencies need checking. Downloaded language data does not install the OCR engine.
- Gujarati gold folder is empty. No paired real-audio corpus or independent multimodal/campaign benchmark exists locally.
- Earlier source manifests can contain obsolete failures/license summaries; perform source/terms review and pin revisions before training or redistribution. Local checksums are not proof of publisher identity.

## Handoff

Continue to [Phase 01](PHASE_01_DATA_AUDIT.md), not a rebuild of the foundation. Preserve backend/frontend architecture and original external resources. Check host ports before launching services; prior validation avoided default port 5433 because it belonged to another application.
