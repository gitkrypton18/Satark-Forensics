# Satark-Forensics

Satark-Forensics is the **SFIC (Satark Fraud Intelligence & Correlation)** platform: an AI-assisted cyber-fraud intelligence workspace for collecting suspicious artifacts, extracting observations, correlating entities, and producing explainable risk assessments.

## Phase 0 foundation

This repository currently contains the platform foundation:

- FastAPI backend with versioned health endpoints and typed domain contracts
- Next.js + TypeScript frontend shell
- PostgreSQL with the `vector` extension through Docker Compose
- Environment configuration and a minimal local developer workflow
- Core pipeline contracts: `Artifact → Observation → Entity → RiskAssessment → Incident → Campaign`

No TRINETRA code or modules are used in this repository.

## Repository layout

```text
backend/        FastAPI service and domain contracts
frontend/       Next.js/TypeScript web shell
data/           Database initialization scripts
docker/         Container-specific files
docs/           Architecture and API notes
scripts/        Local setup helpers
tests/          Cross-service smoke-test notes
```

## Run locally

1. Copy `.env.example` to `.env` and adjust values if needed.
2. Start infrastructure and services:

   ```bash
   docker compose up --build
   ```

3. Open the frontend at `http://localhost:3000`.
4. Check the API at `http://localhost:8000/api/v1/health/live` and `http://localhost:8000/api/v1/health/ready`.

For backend-only development:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate       # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

For frontend-only development:

```bash
cd frontend
npm install
npm run dev
```

## Contracts

The contract models are intentionally transport-friendly and do not contain provider-specific AI behavior. They establish stable boundaries for future ingestion, enrichment, scoring, investigation, and campaign workflows.

See `backend/app/domain/contracts.py` and `docs/ARCHITECTURE.md`.
