# Satark Forensics

Satark Forensics is an AI-assisted, multilingual platform that helps investigators assess suspicious messages, links, emails, screenshots, documents and call recordings for phishing and scam indicators. It turns unstructured evidence into an **explainable research assessment** with extracted indicators, the reasons behind the rating, and the limits of what was checked.

> Every result is a research assessment that needs human review. The system never labels content "safe": no signals is reported as *insufficient evidence*, and model scores are not calibrated probabilities. See [Limitations](#limitations).

## Satark Shield: protection where scams arrive

The project's public face is **Satark Shield**, built for problem statement PS000102 (detect phishing and cyber fraud early, improve awareness, speed up reporting). The same engine now reaches people in four places:

| Surface | What it does | Docs |
|---|---|---|
| **Web app** (`/`, `/check`, `/lookup`, `/awareness`, `/report`) | Check a message, link, email, screenshot, QR or call text; check a phone number, SMS sender ID or UPI ID; learn; report | [docs/FRONTEND_INTEGRATION.md](docs/FRONTEND_INTEGRATION.md) |
| **Chrome/Edge extension** (`extension/`) | Check the page you are on, text you select, links in Gmail and WhatsApp Web; optional warning before a high-risk site | [docs/EXTENSION.md](docs/EXTENSION.md) |
| **Android app** (`mobile/android/`) | Warns on suspicious WhatsApp, Telegram, Gmail and SMS notifications; scans the SMS inbox; share-to-check; number and UPI lookup | [docs/MOBILE.md](docs/MOBILE.md) |
| **Local evaluation** (`backend/tools/eval_private_sms.py`) | Measures false alarms on your own SMS backup, offline and masked | [docs/EVALUATION.md](docs/EVALUATION.md), [docs/PRIVACY.md](docs/PRIVACY.md) |

It is a scam and risky-link warning tool, **not an antivirus**: it does not scan files or remove malware, and it never says anything is "safe". The investigator features described below (cases, graph, copilot, PDF) remain as a back office.

## What it does today

| Input | How it is handled |
|---|---|
| Message / SMS, email text, call transcript | Classified (scam, spam, benign), with intent and social-engineering signals for messages |
| URL | Lexical phishing model plus OpenPhish snapshot lookup (the page itself is not opened) |
| Screenshot (PNG, JPG), PDF | Text extracted with OCR in English, Hindi and Gujarati, then assessed |
| Email file (EML) | Parsed safely (no attachments executed, no remote content loaded), then assessed |
| Call recording (WAV, MP3) | Transcribed locally with Whisper, then assessed |

Each submission runs as a background job and produces a dossier: risk level, reasons by source and strength, extracted URLs/emails/phone numbers/payment handles, extracted text, language, model output, reputation status, limitations, and the original upload for comparison. Investigators sign in, see only their own cases, and administrators manage accounts and read an audit log.

Beyond single items: QR codes in images and PDFs are decoded (never opened); email headers are checked for sender tricks (SPF/DKIM/DMARC shown as claims); live link checks are optional and off by default; a **no-login Check page** (`/check`) gives citizens a plain verdict in English, Hindi and Gujarati with a report helper (1930, cybercrime.gov.in), an awareness page and a help bot; analysts record decisions, group work into cases, ingest whole CSV/JSON datasets, see a **link graph** (2D and 3D) of reused links, numbers and handles, ask an **investigative copilot** questions in plain language, and download a case summary PDF. See [docs/COPILOT_AND_GRAPH.md](docs/COPILOT_AND_GRAPH.md).

```text
sign in -> submit evidence -> job queued -> extract text and indicators -> classify
        -> rule-based risk fusion -> stored assessment -> dossier, history, audit trail
```

## Architecture

```text
Browser -> nginx (TLS) -> Next.js frontend :3000   (landing, sign-in, dashboard)
                      \-> FastAPI backend  :8000   (auth, jobs, audit, evidence) -> PostgreSQL + pgvector
                                |-> ml/src pipeline: TF-IDF/logistic models, SGD URL model, OCR, Whisper, fastText
                                |-> model resources (read-only volume), evidence uploads (volume)
```

- **Backend:** FastAPI, PostgreSQL, one worker process with an in-process job pool. Cookie sessions (HTTP-only, same-site) with CSRF header, PBKDF2 passwords, roles, login throttling, audit log, optional retention.
- **Frontend:** Next.js 16 and React 19, a Tailwind/Radix interface adapted from the owner's Trinetra Forensics project. The browser only calls same-origin `/api/v1`, which Next.js proxies to the backend.
- **ML:** classical models, chosen for speed and explainability; no heavy model runs on the default text path. Training notebooks and code are in `ml/`.

## Quick start (Docker)

Prerequisites: Docker, and the model resource folder (about 350 MB is needed at run time; see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) section 1.1).

```bash
cp .env.example .env
# edit .env: POSTGRES_PASSWORD, AUTH_SECRET (openssl rand -hex 32), ML_RESOURCES_HOST_DIR,
# and COOKIE_SECURE=false when you are only trying it on http://localhost
docker compose up -d --build
```

Open http://localhost:3000. The first account you register becomes the administrator; after that sign-up closes and administrators create accounts. The backend needs about 20 seconds to load the models before it reports ready (`GET /api/v1/health/ready`).

`WITH_MEDIA=false` builds a much smaller backend image (text, URL and email only, no OCR or audio).

## Development without Docker

```bash
# database
docker compose up -d db
# backend (Python 3.13)
pip install -r ml/requirements.txt -r backend/requirements.txt
cd backend && DATABASE_URL=postgresql://sfic:<password>@127.0.0.1:5433/sfic ML_RESOURCES_DIR=<resources> \
  AUTH_SECRET=<32+ chars> uvicorn app.main:app --port 8000
# frontend (Node 22)
cd frontend && npm ci && npm run dev
```

## Tests

```bash
(cd backend && pytest -q)      # API, auth, jobs, evidence, security; PostgreSQL tests are opt-in
(cd ml && pytest -q)           # pipeline, extraction, data audit, export contracts
(cd frontend && npx tsc --noEmit && npx eslint . && npm run build)
```

Tests that need the local resource folder or a database skip themselves when it is absent, so a clean machine passes. Set `SATARK_RESOURCE_ROOT` and `SFIC_TEST_DATABASE_URL` to run them. A manual end-to-end checklist is in [tests/SMOKE_TESTS.md](tests/SMOKE_TESTS.md).

## Repository layout

```text
backend/    FastAPI application and tests
frontend/   Next.js application
ml/         pipeline source, training notebooks, tests, requirements
data/       database initialisation
deploy/     nginx configuration and backup script
tools/      brand asset generation
docs/       product, engineering, deployment and brand documentation
```

## Documentation

[Documentation index](docs/README.md) · [Deployment guide](docs/DEPLOYMENT.md) · [Backend](docs/BACKEND.md) · [Link graph and copilot](docs/COPILOT_AND_GRAPH.md) · [Data needed from the owner](docs/DATA_REQUIRED_FROM_OWNER.md) · [External evaluation](docs/EXTERNAL_EVALUATION.md) · [Frontend integration](docs/FRONTEND_INTEGRATION.md) · [Architecture](docs/ARCHITECTURE.md) · [ML training and status](docs/ML_TRAINING.md) · [Brand](docs/BRAND.md) · [Product requirements](docs/PRD.md)

## Limitations

These are known and documented, not hidden:

- **Model quality is research-grade.** The URL model has a benign false-positive rate near 10%; legitimate OTP and bank warnings can be flagged; the transcript model was tested on only 9 benign examples; natural Gujarati and real scam-call audio have no independent benchmark. The registry states `production_quality_claim: false`.
- **Live checks are opt-in and off by default.** Pages are not opened unless the operator enables it and the user opts in; SPF and DMARC are shown as claims, not verified. QR codes in images and PDFs are decoded but never opened.
- **Copilot and graph limits.** The investigative copilot answers from fixed queries; its optional Gemini/Groq phrasing layer is off by default and untested against live providers. Linked groups ("campaigns") are proposals for an analyst to confirm. Not built: vector similarity search and a formal incident workflow (cases are the grouping unit).
- **Single instance.** One backend process; login lockout and job dispatch are per process.

## License

See [LICENSE](LICENSE).
