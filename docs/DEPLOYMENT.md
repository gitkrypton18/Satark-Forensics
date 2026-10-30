# Deployment guide

Living document. Update the [status table](#2-deployment-readiness-status) and the [change log](#14-change-log) whenever a deployment-relevant change lands. Backend behaviour is defined in [BACKEND.md](BACKEND.md), frontend/API contracts in [FRONTEND_INTEGRATION.md](FRONTEND_INTEGRATION.md), and the model/resource layout in [DATA_RESOURCES.md](DATA_RESOURCES.md).

Last updated: 2026-10-31. Targets, in priority order:

1. **Hostinger VPS** (purchased: 16 GB RAM, 4 vCPU, 120 GB disk) — primary production target.
2. **AWS** — alternative or later target.
3. **Free tiers** (Vercel, Render, Railway and similar) — demos and the frontend only.

> Rule for this document: a step is written as done only if it was run and checked. Everything else is marked **Planned** or **Verify**. Provider prices, free-tier limits and console layouts change; check the provider's current pricing and docs page before relying on a number here.

---

## 1. What gets deployed

| Component | Technology | Port | Notes |
|---|---|---|---|
| Frontend | Next.js 16, React 19 | 3000 | Static pages plus client-side API calls. `NEXT_PUBLIC_*` values are baked in at **build** time. |
| Backend | FastAPI (Python 3.13), uvicorn | 8000 | Loads 10 saved scikit-learn models into memory on start (about 20 s). Runs background analysis jobs in-process. |
| Database | PostgreSQL 17 with pgvector (`pgvector/pgvector:pg17`) | 5432 | Holds `analysis_jobs` today; users, artifacts and incidents later. |
| Evidence storage | Local directory (`UPLOAD_DIR`) | — | Original uploads for background file jobs, named by SHA-256. Object storage (S3) is **Planned**. |
| Model resources | Read-only directory (`ML_RESOURCES_DIR`) | — | Saved model bundles, language-ID model, Whisper, OCR language packs, threat feed. Not stored in git. |

### 1.1 What the backend needs at run time (not the whole `Resources/` folder)

`F:\HACKHATHONS\Resources` is about 7.5 GB. Inference needs only a small part of it:

| Path under `Resources/` | Size | Needed for |
|---|---|---|
| `trained_models/` | 24 MB | The 10 classifiers and `deployment_selection.json` (required) |
| `models/language_id/` | ~1 MB | Language identification (fastText) |
| `models/asr/whisper-base/` | 282 MB | Audio transcription |
| `assets/ocr/tessdata_fast/` | ~20 MB | OCR language packs (English, Hindi, Gujarati) |
| `threat_intel/openphish/` | small | Reputation snapshot lookup |
| `models/embeddings/` | 470 MB | **Not** in the default analysis path; copy only if you use embeddings |

Do **not** copy `datasets/`, `processed/`, `splits/`, `benchmarks/`, `experiments/` or `runtime/` (Windows Python environments, about 2.4 GB). They are for training and are not read by the API. Copying the needed subset is roughly 350 MB, not 7.5 GB.

---

## 2. Deployment readiness status

Verified means run and checked on the developer PC (Windows host) on 2026-10-31.

| Capability | Status | Detail |
|---|---|---|
| Backend on Windows host + local Postgres | **Verified** | 51 backend tests, 96 ML tests, live text and audio jobs. |
| Backend in a Linux container | **Blocked (B1, B2)** | See below. |
| Frontend production build | **Verified** | `next build` passes for the Trinetra-based Satark frontend (landing, login, overview, analyse, history, investigators, settings). |
| Frontend ↔ backend through the Next.js `/api` proxy | **Verified** | Browser on `localhost:3000` signed in, submitted evidence and read results through same-origin `/api/v1`. No CORS involved. |
| Authentication (backend) | **Verified** | Users, tokens, roles, throttling, job ownership; 66 backend tests plus a live run. See [section 9](#9-authentication-and-authorization). |
| Login page and protected frontend | **Verified (dev PC)** | First-account registration, sign-in, protected pages, admin user management, ingestion and result view exercised in a real browser. |
| TLS, reverse proxy, backups | **Planned** | Steps in [section 5](#5-hostinger-vps-primary-target). |
| Storage on S3 | **Planned** | Needs a storage abstraction in the backend. |

### Known blockers (fix before the first real deployment)

| ID | Blocker | Why it matters | Fix |
|---|---|---|---|
| B1 | The model registry (`trained_models/deployment_selection.json`) stores **absolute Windows paths** such as `F:\HACKHATHONS\Resources\trained_models\...`. | The backend cannot load models on Linux, or at any other path. `/health/ready` returns 503. | **Planned:** add a path-remap setting in the backend, for example `ML_REGISTRY_PATH_MAP="F:\HACKHATHONS\Resources=/resources"`. The registry file stays unmodified. |
| B2 | OCR, audio decoding and Whisper call `runtime/media_native/Library/bin/tesseract.exe` and `ffmpeg.exe` (Windows binaries). | Images, PDF-OCR and audio fail on Linux. Text, URL, email and transcript analysis do not use them. | **Planned:** make `MediaExtractor` fall back to system `tesseract` and `ffmpeg` (`apt install tesseract-ocr tesseract-ocr-hin tesseract-ocr-guj ffmpeg`). |
| B3 | ~~Build-time API URL passed only at run time.~~ **Resolved 2026-10-31.** The browser now calls same-origin `/api/v1` and Next.js proxies it to `APP_BACKEND_URL`, which is a **build argument** (`frontend/Dockerfile`, `docker-compose.yml`). | Changing the backend address needs a frontend rebuild. | Done; remember to rebuild after changing `APP_BACKEND_URL`. |
| B4 | `docker-compose.yml` publishes the database on `${POSTGRES_PORT}` for all interfaces. | The database would be reachable from the internet. | In production bind to loopback (`127.0.0.1:5433:5432`) or remove `ports:` from `db`. |
| B5 | ~~No authentication.~~ **Resolved 2026-10-31** (backend auth plus login UI). | — | Set `AUTH_SECRET` before going public; the server refuses to start in production without it. |
| B6 | ~~CORS accepts a single origin.~~ **No longer applies** when the frontend proxies `/api` (the default). It matters only if a browser calls the backend directly. | — | Keep `FRONTEND_ORIGIN` correct for direct calls. |

| B7 | The backend image installs only `backend/requirements.txt`, but the analysis code in `ml/` also needs `pandas`, `tldextract`, `pyarrow` and `requests`; the `ml/` source is only mounted, not installed. | The container would fail to import the pipeline even after B1 and B2. | **Planned:** build the backend image from the repository root so it can install `ml/requirements.txt` (and `ml/requirements-media.txt` for OCR/audio), or install both in the image. |

If your Hostinger plan is a **Windows** VPS, B1 and B2 do not apply, and you can run the host-run setup exactly as on the dev PC. The rest of this guide assumes **Ubuntu 24.04 LTS**, which is the common Hostinger VPS image. Confirm the OS in the Hostinger panel.

---

## 3. Environment variables

### 3.1 Backend (`backend/` — read by `app/core/config.py`)

Names are case-insensitive. Values below are examples; never commit real secrets.

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `DATABASE_URL` | yes | none | `postgresql://USER:PASSWORD@HOST:5432/DB`. URL-encode special characters in the password. |
| `ML_RESOURCES_DIR` | yes | none | Directory that contains `trained_models/`, `models/`, `assets/`, `threat_intel/`. Fixed by the operator; a request cannot change it. |
| `ML_SOURCE_DIR` | no | `<repo>/ml` | Directory containing the `src` package (`src.analyze_local`). |
| `FRONTEND_ORIGIN` | yes in prod | `http://localhost:3000` | The one browser origin allowed by CORS, for example `https://app.example.com`. |
| `UPLOAD_DIR` | yes in prod | `<repo>/data/local/uploads` | Where background file jobs keep original uploads. Must be on persistent disk. |
| `PRELOAD_MODELS` | no | `true` | Load models and recover queued jobs at startup. Keep `true` in production. |
| `MAX_UPLOAD_BYTES` | no | 10485760 | Per-file cap for images, PDF, EML. |
| `MAX_AUDIO_UPLOAD_BYTES` | no | 26214400 | Per-file cap for audio. |
| `MAX_TEXT_CHARS` | no | 100000 | Cap for pasted text. |
| `RATE_LIMIT_REQUESTS` | no | 20 | Requests per window per client IP on `/analyze` and `/jobs`. |
| `RATE_LIMIT_WINDOW_SECONDS` | no | 60 | Window length. |
| `MAX_CONCURRENT_ANALYSES` | no | 2 | Concurrent model runs. Raise with RAM and CPU. |
| `JOB_MAX_WORKERS` | no | 2 | Background worker threads. |
| `JOB_MAX_ATTEMPTS` | no | 2 | Attempts per job for transient failures. |
| `APP_ENV` | no | `development` | `production` in production. |
| `LOG_LEVEL` | no | `INFO` | Python log level. |

Behind a reverse proxy, the rate limiter sees the proxy's address unless the proxy IP handling is configured. Check this before relying on per-client limits (**Verify**).

**Authentication** (implemented):

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `AUTH_SECRET` | **yes in production** | none | Token signing key, at least 32 characters. Generate with `openssl rand -hex 32`. Changing it signs everyone out. Without it, production refuses to start. |
| `AUTH_TOKEN_TTL_HOURS` | no | 12 | Access-token lifetime. |
| `AUTH_ALLOW_SIGNUP` | no | `false` | Keep `false` in production. The first account can always register and becomes admin; admins create the rest. |
| `AUTH_MIN_PASSWORD_LENGTH` | no | 10 | Password policy. |
| `AUTH_MAX_FAILED_LOGINS` | no | 8 | Failures before a username is locked. |
| `AUTH_LOCK_MINUTES` | no | 5 | Lock duration. |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | no | none | Creates the first administrator at startup if no users exist. Remove after first start. |

**Planned with the registry fix:** `ML_REGISTRY_PATH_MAP` (see B1).

### 3.2 Database container

| Variable | Purpose |
|---|---|
| `POSTGRES_DB` | Database name (default `sfic`). |
| `POSTGRES_USER` | Database user (default `sfic`). |
| `POSTGRES_PASSWORD` | **Required**; compose refuses to start without it. Use a long random value. |
| `POSTGRES_PORT` | Host port for local development only. |

### 3.3 Frontend (`frontend/`)

| Variable | When read | Purpose |
|---|---|---|
| `APP_BACKEND_URL` | **Build time** (Docker build argument) | Where the Next.js server proxies `/api/*`, for example `http://backend:8000` in compose or `http://127.0.0.1:8000` on one machine. Not exposed to the browser. Rebuild after changing it. |
| `NEXT_PUBLIC_API_BASE_URL` | **Build time**, optional | Leave unset. When set (for example `https://api.example.com/api/v1`) the browser calls that backend directly, which brings CORS and `FRONTEND_ORIGIN` back into play. |

Never put secrets in `NEXT_PUBLIC_*` variables; they are visible in the browser.

### 3.4 Docker Compose (repo root `.env`)

`.env.example` lists `POSTGRES_*`, `DATABASE_URL` (host-run backend only), `ML_RESOURCES_DIR`, `ML_RESOURCES_HOST_DIR` (host folder mounted read-only as `/resources` in the backend container), `FRONTEND_ORIGIN` and `NEXT_PUBLIC_API_BASE_URL`. Copy it to `.env` and fill it in. `.env` is git-ignored.

---

## 4. How the frontend, backend and database connect

```text
Browser ──HTTPS──► reverse proxy (nginx)
                     ├─ /          ► frontend :3000
                     └─ /api/      ► backend  :8000 ──► PostgreSQL :5432 (private network)
                                              └──────► UPLOAD_DIR, ML_RESOURCES_DIR (disk)
```

**Default (implemented): same origin through Next.js.** The browser only ever calls `/api/v1/...` on the site's own origin. The Next.js server forwards `/api/*` to `APP_BACKEND_URL` (30 MB body limit, 120 s proxy timeout). No CORS, no backend address in the bundle. With nginx in front you can send everything to the frontend on port 3000, or (slightly more efficient) route `/api/` straight to the backend as shown in section 5.6. `FRONTEND_ORIGIN` and `NEXT_PUBLIC_API_BASE_URL` can stay at their defaults.

**Split domains** (for example frontend on Vercel, backend on a VPS): either keep the proxy and set `APP_BACKEND_URL` to the public API URL in the Vercel build environment (simplest, no CORS), or call the backend directly by setting `NEXT_PUBLIC_API_BASE_URL` and `FRONTEND_ORIGIN` to the exact Vercel origin. The API allows only `GET`, `POST` and the headers `Content-Type` and `Idempotency-Key`. Authentication then uses the `Authorization: Bearer` header, not cookies.

**Request flow for the Analyse feature**

1. Short text: `POST /api/v1/analyze`.
2. Audio, PDF, images, long input: `POST /api/v1/jobs` (send an `Idempotency-Key` header), then poll `GET /api/v1/jobs/{id}` every 1–2 s until `succeeded` or `failed`.
3. All responses carry `assessment_status: research_assessment_review_required`; the UI must never present a result as "safe".

**Proxy requirements:** allow request bodies up to about 30 MB, raise the read timeout above 60 s for `/api/`, forward `X-Forwarded-For`, and pass `Host`.

---

## 5. Hostinger VPS (primary target)

Plan: 16 GB RAM, 4 vCPU, 120 GB disk, Ubuntu 24.04 (**Verify** in the panel).

### 5.1 Capacity plan

| Item | Estimate | Note |
|---|---|---|
| PostgreSQL | 0.5–1 GB RAM | Tune later. |
| Backend with 10 models | several GB RAM | Measure with `docker stats`. Whisper (PyTorch) is the heavy part. |
| Frontend (`next start`) | ~0.3 GB RAM | |
| OS and cache | 2 GB | |
| Disk | ~5 GB for images/models; uploads grow | Keep 30 percent free. Monitor `UPLOAD_DIR`. |

The VPS fits the whole stack comfortably. Start with `MAX_CONCURRENT_ANALYSES=2` and `JOB_MAX_WORKERS=2`, then raise to 3–4 after measuring.

### 5.2 First-time server setup

Run as root once, then use a normal user.

```bash
# 1. Update and create a deploy user
apt update && apt -y upgrade
adduser deploy && usermod -aG sudo deploy
rsync --archive --chown=deploy:deploy ~/.ssh /home/deploy

# 2. Firewall: only SSH, HTTP, HTTPS
ufw default deny incoming && ufw default allow outgoing
ufw allow OpenSSH && ufw allow 80/tcp && ufw allow 443/tcp
ufw enable

# 3. Harden SSH: edit /etc/ssh/sshd_config
#    PasswordAuthentication no ; PermitRootLogin no   (test a second SSH session first)
systemctl restart ssh
apt -y install fail2ban unattended-upgrades

# 4. Swap as a safety net
fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab

# 5. Docker Engine + compose plugin (official convenience script)
curl -fsSL https://get.docker.com | sh
usermod -aG docker deploy
```

Do not open ports 3000, 8000 or 5432 in the firewall; the proxy is the only public entry.

### 5.3 Get the code and the model resources onto the server

```bash
# As deploy
sudo mkdir -p /srv/satark/{resources,uploads,backups} && sudo chown -R deploy:deploy /srv/satark
cd /srv/satark && git clone https://github.com/gitkrypton18/Satark-Forensics.git app
```

From the Windows PC, copy only the runtime subset (about 350 MB). Example with `scp` from PowerShell:

```powershell
$src = "F:\HACKHATHONS\Resources"
$dst = "deploy@SERVER_IP:/srv/satark/resources"
scp -r "$src\trained_models" "$src\threat_intel" "$src\assets" $dst
scp -r "$src\models\language_id" "$src\models\asr" "${dst}/models/"   # create /srv/satark/resources/models first
```

Verify on the server:

```bash
ls /srv/satark/resources/trained_models/deployment_selection.json
du -sh /srv/satark/resources
```

The model files were trained on Windows with pinned library versions (Python 3.13, scikit-learn 1.7.2, numpy 2.2.6, joblib 1.5.2). The backend image must use the same versions (`backend/requirements.txt` already pins them). A mismatch can fail to load or change results. Record the checksums (`checksums.sha256` inside each bundle is verified at load).

### 5.4 Configure

```bash
cd /srv/satark/app
cp .env.example .env
nano .env
```

Minimum production values:

```ini
APP_ENV=production
POSTGRES_PASSWORD=<long random value>
ML_RESOURCES_HOST_DIR=/srv/satark/resources
FRONTEND_ORIGIN=https://app.example.com
NEXT_PUBLIC_API_BASE_URL=https://app.example.com/api/v1
```

Also apply the fixes for B1–B4 before building (they are code and compose changes, tracked in the status table). Until B1/B2 are done, the Linux container cannot run the models.

### 5.5 Build and start

```bash
docker compose build
docker compose up -d
docker compose ps
docker compose logs -f backend      # wait for "model registry: 10 classifiers loaded"
curl -s http://127.0.0.1:8000/api/v1/health/ready
```

Expected readiness response: HTTP 200 with `database.ok` and `model_registry.ok` true. A 503 names the failing check.

### 5.6 Reverse proxy and TLS (nginx + Let's Encrypt)

Point a DNS A record for your domain at the server IP first.

```bash
sudo apt -y install nginx certbot python3-certbot-nginx
sudo nano /etc/nginx/sites-available/satark
```

```nginx
server {
    server_name app.example.com;
    client_max_body_size 30m;

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
    }
    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

The backend routes live under `/api/v1/...`, so the proxy path is passed through unchanged.

```bash
sudo ln -s /etc/nginx/sites-available/satark /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d app.example.com      # issues the certificate and sets up renewal
```

For production, bind the containers to loopback so only nginx can reach them: use `ports: ["127.0.0.1:8000:8000"]` for the backend, `["127.0.0.1:3000:3000"]` for the frontend, and remove the public `db` port.

### 5.7 Start on boot and restart on failure

Add `restart: unless-stopped` to each service in compose (**Planned**). Docker itself starts on boot (`systemctl enable docker`).

### 5.8 Backups

```bash
# Nightly database dump (cron: crontab -e as deploy)
0 2 * * * docker exec satark-forensics-db-1 pg_dump -U sfic sfic | gzip > /srv/satark/backups/db-$(date +\%F).sql.gz
# Keep 14 days
30 2 * * * find /srv/satark/backups -name 'db-*.sql.gz' -mtime +14 -delete
```

Also back up `/srv/satark/uploads` (original evidence) and `.env`. Keep at least one copy **off the server** (Hostinger snapshots, another provider, or object storage). Test a restore: `gunzip -c db-DATE.sql.gz | docker exec -i satark-forensics-db-1 psql -U sfic sfic`.

### 5.9 Update procedure

```bash
cd /srv/satark/app
git pull
docker compose build
docker compose up -d
curl -s http://127.0.0.1:8000/api/v1/health/ready
```

Rollback: `git checkout <previous-commit>` then repeat the build and `up -d`. Database schema changes must be backward compatible until a migration tool is added (**Planned**; `data/init.sql` runs only when the database volume is first created, but the backend also creates job tables at startup).

### 5.10 Operations

- Logs: `docker compose logs --tail=200 backend`.
- Resource use: `docker stats`, `df -h`, `free -h`.
- Uptime: add an external monitor (for example UptimeRobot) on `https://app.example.com/api/v1/health/ready`.
- Retention of evidence in `UPLOAD_DIR` has no policy yet; decide one before real casework (**Planned**).

---

## 6. AWS

Two sensible shapes. Choose by how much you want AWS to manage.

### 6.1 Option A — single EC2 instance (same as the Hostinger layout)

1. **Instance:** 4 vCPU, 16 GB RAM class (for example the `m6i.xlarge` or `t3.xlarge` family; check current availability and price), Ubuntu 24.04, 100 GB gp3 volume.
2. **Network:** security group allowing inbound 22 (your IP only), 80 and 443 (public). Keep 5432 closed.
3. **Elastic IP** attached, DNS A record to it.
4. Follow [section 5](#5-hostinger-vps-primary-target) from step 5.2 onward (Docker, resources, nginx, certbot, backups).
5. Backups: EBS snapshots (Data Lifecycle Manager) plus the `pg_dump` cron.

### 6.2 Option B — managed services

| Need | AWS service | Notes |
|---|---|---|
| Database | RDS for PostgreSQL | Choose an engine version that supports **pgvector** (**Verify**). Enable the `vector` extension: `CREATE EXTENSION vector;`. Private subnet, security group allowing only the backend. Multi-AZ and automated backups for production. |
| Backend | ECS on Fargate (or an EC2 instance) | Image in ECR. Needs enough memory for the models (start at 8–16 GB task memory, **Verify** by measurement). Mount model resources via an EFS volume or bake a read-only layer. |
| Evidence storage | S3 | **Planned:** the backend writes to a local directory today; S3 needs a storage abstraction. Block public access, enable encryption and versioning. |
| Frontend | Amplify Hosting, or the same container behind the load balancer | Set `NEXT_PUBLIC_API_BASE_URL` at build time. |
| TLS and routing | Application Load Balancer with an ACM certificate | Route `/api/*` to the backend, everything else to the frontend. Raise the idle timeout above 60 s. |
| Secrets | Secrets Manager or SSM Parameter Store | Inject `DATABASE_URL`, `AUTH_SECRET`, `POSTGRES_PASSWORD`. Never bake secrets into images. |
| Logs and alarms | CloudWatch | Alarm on 5xx rate, memory and disk. |

IAM: give the backend task a role limited to its own S3 prefix and secrets. Do not use long-lived access keys in `.env`.

---

## 7. Free-tier deployment (demos and frontend-only)

**Verify every limit on the provider's current pricing page.** Free plans change often.

| Platform | Good for | Not good for |
|---|---|---|
| **Vercel (Hobby)** | The Next.js frontend. Set `NEXT_PUBLIC_API_BASE_URL` in project settings (it is used at build time) and redeploy after changing it. | The backend. It is not a place for long-running Python with large models. The Hobby plan is intended for non-commercial use. |
| **Render (free web service)** | A small demo service. | The full backend: free instances have small memory (about 512 MB), sleep after inactivity, and start slowly. The models plus Whisper will not fit. Free Postgres on Render is time-limited (**Verify**). |
| **Railway** | Short trials. | Permanent free hosting: it is now credit/trial based (**Verify**). |
| **Neon / Supabase (free Postgres)** | A hosted free database for demos; both support the `vector` extension (**Verify** current limits). | Production evidence data. |

**Practical recommendation:** use the free tier for the **frontend only** (Vercel) and point it at the backend on the Hostinger VPS. In that split setup set `FRONTEND_ORIGIN` to the Vercel URL, serve the API over HTTPS, and use bearer tokens.

A text-only free demo backend (disabling Whisper and OCR) may be possible on a larger free allowance, but the 10-model registry still needs more memory than a 512 MB instance; **measure** before promising it.

---

## 8. Database and storage

**Today:** the backend creates the `analysis_jobs` table at startup, and `data/init.sql` creates the same table plus the `vector` extension on first volume creation. There is no migration tool yet.

**Planned:** users and sessions, artifacts, observations, entities, assessments, incidents and an audit log, with a migration tool (for example Alembic) so schema changes are versioned and reversible.

**Rules**

- The database is never exposed to the internet. Only the backend connects.
- Use one database user for the app with only the rights it needs; use a separate admin user for migrations and backups.
- Keep `pgdata` on a persistent volume (`sfic-postgres`). `docker compose down -v` **deletes it**; never use `-v` on production.
- `UPLOAD_DIR` holds original evidence. Files are named by SHA-256, so identical uploads share one file. Restrict permissions to the service user and back it up.
- Define retention and deletion rules before storing real casework.

---

## 9. Authentication and authorization

**Status: backend built and verified (2026-10-31); the login page is not built yet.** Decision recorded 2026-10-31: a Trinetra-style login page with a full database-backed backend and proper authentication. Trinetra is the owner's own MIT-licensed project, and its code may be reused. The backend follows Trinetra's design, adapted for PostgreSQL (details in [BACKEND.md](BACKEND.md) section 2c):

- **Users table** in PostgreSQL: `username` (unique, lowercase), `password_hash`, per-user salt, `role` (`admin`, `analyst`), `token_version`, `created_at`, `disabled`.
- **Password hashing:** PBKDF2-HMAC-SHA256 with at least 210,000 iterations and a per-user salt (as in Trinetra), or Argon2id. Minimum length 8 (raise to 12 for production).
- **Access token:** short-lived signed JWT (HS256) carrying `sub`, `role`, `exp`, and `token_version`, sent as `Authorization: Bearer <token>`. Changing a password or disabling a user bumps `token_version`, which invalidates older tokens.
- **Throttling:** lock an account for several minutes after repeated failed logins, and rate limit the login route by client IP.
- **Endpoints:** `POST /auth/register` (only while `AUTH_ALLOW_SIGNUP=1`), `POST /auth/login`, `GET /auth/me`, `POST /auth/logout`, `POST /auth/change-password`. Every analysis and job route requires a valid token; job ids are scoped to the user who created them, and admins can see all.
- **First administrator:** the first account created becomes `admin`, or is created from `ADMIN_USERNAME` and `ADMIN_PASSWORD` on first start. Disable open sign-up afterwards.
- **Frontend (built):** Trinetra's login and registration pages, a protected app shell, and an admin-only Investigators page. The token is kept in `localStorage` as in Trinetra: simple, but readable by any script on the page, so the frontend must never render untrusted HTML (results are shown as plain text), and an HTTP-only cookie is the stronger option now that the browser and API share one origin.
- **Transport:** HTTPS only. Never run login over plain HTTP.

**First-start procedure:** set `AUTH_SECRET` and `AUTH_ALLOW_SIGNUP=false`. Register the first account from the login page (it becomes admin), or set `ADMIN_USERNAME`/`ADMIN_PASSWORD` for the first start and remove them afterwards. Create further accounts from the admin screen. Keep the proxy on HTTPS only.

---

## 10. Pre-launch checklist

- [ ] B1–B6 resolved or consciously accepted
- [ ] `.env` filled with strong, unique secrets; not committed
- [ ] Firewall allows only 22, 80, 443; SSH key-only login
- [ ] HTTPS certificate issued and auto-renewing
- [ ] Database not reachable from outside the server
- [ ] `/api/v1/health/ready` returns 200 through the public URL
- [ ] A full path works through the public site: paste text, upload a screenshot, upload audio (background job), view the result
- [ ] `AUTH_SECRET` set (32+ characters); `AUTH_ALLOW_SIGNUP=false`; first admin created; bootstrap `ADMIN_*` variables removed
- [ ] Nightly database backup plus off-server copy; one restore tested
- [ ] Monitoring and an alert on the readiness URL
- [ ] Every page states that results are research assessments requiring human review

---

## 11. Troubleshooting

| Symptom | Likely cause | Check |
|---|---|---|
| `/health/ready` 503, `model_registry` false | Registry paths (B1), missing `ML_RESOURCES_DIR`, wrong library versions | `docker compose logs backend`; confirm the mount and `deployment_selection.json` |
| `/health/ready` 503, `database` false | Wrong `DATABASE_URL`, db not healthy, special characters in the password not URL-encoded | `docker compose ps`; test with `psql` |
| Browser error "Cannot reach the analysis service" | Wrong `NEXT_PUBLIC_API_BASE_URL` baked at build (B3), CORS origin mismatch, backend still loading models (about 20 s) | Browser network tab; rebuild the frontend |
| 413 on upload | Proxy `client_max_body_size` or app limits | nginx config; `MAX_UPLOAD_BYTES` |
| 429 | Rate limit, or every client seen as the proxy IP | `RATE_LIMIT_*`; proxy header handling |
| Image or audio job fails on Linux | B2 (Windows-only OCR/ffmpeg binaries) | Install system `tesseract` and `ffmpeg` and apply the fix |
| Jobs stay `queued` after a restart | Backend not started with `PRELOAD_MODELS=true`, or the database was unavailable at startup | Startup log lines |
| Models load but results differ from the dev PC | Different library versions | Compare `pip freeze` with `requirements.txt` |

---

## 12. CI/CD preparation (planned; commands verified locally)

No pipeline exists yet. The repository is arranged so one can be added without crashing on machine-specific paths. These commands were run on 2026-10-31 in a **clean virtual environment with no model resources and no database**:

```bash
# Python (3.13)
pip install -r ml/requirements.txt -r backend/requirements.txt
(cd backend && pytest -q)     # 63 passed, 3 skipped
(cd ml && pytest -q)          # 88 passed, 8 skipped

# Frontend (Node 22)
cd frontend
npm ci
npx tsc --noEmit
npx eslint .
APP_BACKEND_URL=http://backend:8000 npm run build
```

Notes for the pipeline:

- Tests that need the local `Resources` folder or PostgreSQL **skip** instead of failing. Set `SATARK_RESOURCE_ROOT` to run the resource-backed tests where the folder exists. To run the PostgreSQL tests (job store, user store), start a `pgvector/pgvector:pg17` service and set `SFIC_TEST_DATABASE_URL`.
- The heavy optional libraries (`torch`, `transformers`, OCR, audio) are not needed by the tests; they are listed in `ml/requirements-media.txt`.
- Keep model files, datasets and `.env` out of the repository and out of CI. Production images take model resources from a mounted volume (section 5.3).
- Do not run `docker compose down -v` against production.

## 13. How to keep this document current

When a change lands that affects deployment, update in the same commit:

1. The [status table](#2-deployment-readiness-status) and the blocker list (mark an ID resolved with the date and commit).
2. The [environment variables](#3-environment-variables) tables if a setting was added, renamed or removed.
3. The relevant provider section if its steps changed.
4. The [change log](#14-change-log) below.

Only mark a step verified after running it, and say where (dev PC, Hostinger, AWS, free tier).

## 14. Change log

| Date | Change | Verified where |
|---|---|---|
| 2026-10-31 | Document created. Backend jobs and risk fusion are implemented; Linux container, authentication and TLS are not. | Dev PC (Windows host) for the backend and frontend items marked Verified |
| 2026-10-31 | Frontend replaced with the Trinetra-based Satark interface. Browser now calls same-origin `/api/v1` through a Next.js proxy; `APP_BACKEND_URL` is a build argument. B3, B5 and B6 resolved. | Dev PC (production build; real-browser run against live backend and PostgreSQL) |
| 2026-10-31 | Backend authentication added (users, tokens, roles, job ownership). New `AUTH_*` and `ADMIN_*` variables. B5 narrowed to the missing login page. | Dev PC (66 backend tests; live run on real PostgreSQL) |
| 2026-10-31 | Repository cleaned for CI: unused frontend components and packages removed, `ml/requirements.txt` added, test resource paths made configurable, lint errors fixed. Blocker B7 recorded. | Clean virtual environment (backend 63 passed/3 skipped, ml 88 passed/8 skipped); frontend type-check, lint and build clean |
