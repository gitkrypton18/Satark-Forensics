# Satark-Forensics

Satark-Forensics is an AI-assisted, multilingual cyber-fraud intelligence platform for analysing suspicious messages, URLs, emails, screenshots, documents, and calls. It converts unstructured evidence into explainable risk assessments, connected incidents, and campaign-level intelligence for investigators.

## Core capabilities

- Multimodal fraud-evidence ingestion
- Multilingual text extraction and analysis
- Suspicious URL, domain, email, phone, account, and wallet detection
- Explainable risk scoring with evidence-backed reasons
- Entity extraction and cross-artifact correlation
- Incident creation and investigation workflows
- Coordinated fraud-campaign detection
- Investigator copilot for evidence discovery and case summarisation

## Intelligence model

```text
Artifact → Observation → Entity → Risk Assessment → Incident → Campaign
```

Every conclusion must remain traceable to its source artifact. Automated outputs are decision support, not replacements for investigator judgement.

## Technology

- **Backend:** FastAPI and Python
- **Frontend:** Next.js, React, and TypeScript
- **Database:** PostgreSQL with pgvector
- **Runtime:** Docker Compose

## Repository structure

```text
backend/        API, domain contracts, services, and tests
frontend/       Investigator-facing web application
data/           Database initialization assets
docs/           Product and engineering documentation
tests/          Cross-service validation guidance
```

## Documentation

- [Product Requirements](docs/PRD.md)
- [Technical Requirements](docs/TRD.md)
- [System Architecture](docs/ARCHITECTURE.md)
- [Backend Design](docs/BACKEND.md)
- [Frontend Integration](docs/FRONTEND_INTEGRATION.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)

## Local development

Copy `.env.example` to `.env`, then start the application:

```bash
docker compose up --build
```

Services:

- Web application: `http://localhost:3000`
- API documentation: `http://localhost:8000/docs`
- API liveness: `http://localhost:8000/api/v1/health/live`
- API readiness: `http://localhost:8000/api/v1/health/ready`

If port `5433` is already in use, set `POSTGRES_PORT` in `.env` to another free host port.

## Development principles

- Preserve evidence provenance from ingestion to final conclusion.
- Keep risk scores explainable and reproducible.
- Separate raw evidence, extracted observations, resolved entities, and analyst decisions.
- Treat AI output as untrusted until validated.
- Protect sensitive evidence through least-privilege access and auditable actions.
