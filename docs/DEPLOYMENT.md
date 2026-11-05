# Deployment guide

Living document. Update the [status](#2-deployment-readiness) and the [change log](#14-change-log) whenever a deployment-relevant change lands. Behaviour is defined in [BACKEND.md](BACKEND.md); the interface in [FRONTEND_INTEGRATION.md](FRONTEND_INTEGRATION.md); the model resources in [DATA_RESOURCES.md](DATA_RESOURCES.md).

Last updated: 2026-10-31. Targets, in priority order:

1. **Hostinger VPS** (purchased: 16 GB RAM, 4 vCPU, 120 GB disk): the primary production target.
2. **AWS**: alternative or later.
3. **Free tiers** (Vercel, Render, Railway and similar): the frontend and demos only.

> Rule for this document: a step is called verified only if it was run. Everything else says **Verify** or **Not yet**. Provider prices, free-tier limits and console layouts change; check the provider's current pricing page before relying on a number here.

---

## 1. What gets deployed

Three containers, defined in `docker-compose.yml`. Published ports are bound to `127.0.0.1`, so nothing is reachable from the network until nginx is put in front.

| Service | Image | Port | Memory at idle (measured) |
|---|---|---|---|
| `db` | `pgvector/pgvector:pg17` | 5432 (loopback) | ~80 MB |
| `backend` | built from `backend/Dockerfile` (FastAPI, Python 3.13) | 8000 (loopback) | ~590 MB with the 10 classifiers and Whisper loaded |
| `frontend` | built from `frontend/Dockerfile` (Next.js standalone, Node 22) | 3000 (loopback) | ~46 MB |

Plus two volumes (`sfic-postgres` for the database, `sfic-uploads` for original evidence) and the **model resource folder**, mounted read-only into the backend as `/resources`.

Image sizes: frontend 318 MB; backend 3.25 GB with `WITH_MEDIA=true` (CPU PyTorch, Whisper runtime, Tesseract, ffmpeg, fastText), far smaller with `WITH_MEDIA=false` (text, URL and email analysis only, no OCR or audio).

### 1.1 What the backend needs at run time (not the whole `Resources/` folder)

`F:\HACKHATHONS\Resources` is about 7.5 GB, but inference reads only a small part of it:

| Path under `Resources/` | Size | Needed for |
|---|---|---|
| `trained_models/` | 24 MB | The 10 classifiers and `deployment_selection.json` (required) |
| `models/language_id/` | ~1 MB | Language identification (fastText) |
| `models/asr/whisper-base/` | 282 MB | Audio transcription |
| `assets/ocr/tessdata_fast/` | ~20 MB | OCR language data (English, Hindi, Gujarati) |
| `threat_intel/openphish/` and `threat_intel/public_suffix/` | small | Reputation snapshot and domain parsing |
| `models/embeddings/` | 470 MB | **Not used** by the default analysis path |

Do **not** copy `datasets/`, `processed/`, `splits/`, `benchmarks/`, `experiments/` or `runtime/` (Windows Python environments, 2.4 GB). The server needs about **350 MB**, not 7.5 GB. The `runtime/` folder also contains Windows programs, which the Linux backend never uses (it uses the system `tesseract` and `ffmpeg` installed in the image).

---

## 2. Deployment readiness

Everything below was verified on the developer PC with Docker Desktop: **Linux containers, with the Windows resource folder bind-mounted into the backend**. That exercises the Linux code paths against the real models. It has **not** been run on the Hostinger server itself; do the checklist in [tests/SMOKE_TESTS.md](../tests/SMOKE_TESTS.md) there after the first deployment.

| Capability | Status |
|---|---|
| Backend image builds; container is healthy; loads all 10 classifiers from the registry that records Windows paths | **Verified** |
| Text, Hindi text, PDF, EML, screenshot (OCR) and audio (Whisper on CPU, ffmpeg) jobs run in the Linux container; language ID detects English and Hindi | **Verified** |
| Frontend image builds (standalone output) and proxies `/api` to the backend inside the compose network | **Verified** |
| Browser: sign-in with the cookie session, file upload through the UI, result, evidence preview, audit log, mobile drawer layout | **Verified** |
| nginx config passes `nginx -t` on nginx 1.24 (the version Ubuntu 24.04 ships) | **Verified** (syntax; not yet run with a real certificate) |
| `deploy/backup.sh` produces a database dump and an uploads archive; the dump restores into a scratch database with identical row counts | **Verified** |
| Fresh Python environment from the requirements files, no model resources, no database: backend 82 passed and 6 skipped; ML 93 passed and 8 skipped | **Verified** |
| With PostgreSQL and the real resources: backend 88 passed; ML 101 passed | **Verified** |
| Frontend type-check, lint and production build | **Verified** |
| Runs on the real Hostinger VPS, TLS with a real certificate, DNS, firewall | **Not yet** |
| Behaviour under several simultaneous users and long audio | **Not yet** (measure with `docker stats`) |

### Earlier blockers, all resolved

| ID | Problem | Resolution |
|---|---|---|
| B1 | The model registry records absolute Windows paths | `locate_bundle()` resolves each bundle relative to the registry's own folder; the registry file is untouched |
| B2 | OCR/audio called Windows-only `tesseract.exe`/`ffmpeg.exe`; language ID needed a Windows Python | System `tesseract`/`ffmpeg` and in-process fastText are used off Windows; bundled Windows programs are never run elsewhere (found and fixed when the container tried to run them through the mount) |
| B3 | The API address was baked into the frontend at build time | The browser calls same-origin `/api/v1`; the backend address is the build argument `APP_BACKEND_URL` |
| B4 | The database port was published to all interfaces | All ports bind to `127.0.0.1` |
| B5 | No authentication | Database-backed users, roles, cookie sessions with CSRF protection, throttling, audit log |
| B6 | CORS allowed a single origin | Not needed: one origin through the proxy |
| B7 | The backend image lacked the ML dependencies and source | Multi-stage image built from the repository root with `ml/` installed |

### Remaining caveats (by design or not yet addressed)

- **One backend process.** Login lockout and the job dispatcher keep state in memory, so the image runs one worker. Scaling out needs a shared lock store and a job lease first.
- **Image size.** 3.25 GB with media support; build with `WITH_MEDIA=false` if you do not need screenshots, PDFs or audio.
- **Client address in the audit log.** Requests that reach the backend through the Next.js proxy show the proxy's address. The supplied nginx config sends `/api/` directly to the backend, so real addresses are recorded.
- **Windows hosts: use `127.0.0.1`, not `localhost`,** in a `DATABASE_URL` for a backend running directly on Windows. `localhost` costs about 2 seconds per database connection there (IPv6 timeout), against about 50 ms for `127.0.0.1`. Docker deployments are unaffected.
- **Model quality limits** (benign OTP false positives, Gujarati and call audio not independently validated) are properties of the models, not the deployment. See the README.

---

## 3. Environment variables

Set these in `.env` next to `docker-compose.yml` (copy `.env.example`). `.env` is git-ignored; never commit it.

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `POSTGRES_PASSWORD` | **yes** | none | Database password. Compose refuses to start without it. Use a long random value. |
| `POSTGRES_DB`, `POSTGRES_USER` | no | `sfic` | Database name and user. |
| `POSTGRES_PORT` | no | 5433 | Host (loopback) port for the database. |
| `AUTH_SECRET` | **yes** | none | Signs sessions; at least 32 characters (`openssl rand -hex 32`). Changing it signs everyone out. The backend refuses to start in production without it. |
| `AUTH_ALLOW_SIGNUP` | no | `false` | Keep `false`. The first account becomes admin; admins create the rest. |
| `AUTH_TOKEN_TTL_HOURS` | no | 12 | Session length. |
| `AUTH_MIN_PASSWORD_LENGTH` | no | 10 | Password policy. |
| `AUTH_MAX_FAILED_LOGINS`, `AUTH_LOCK_MINUTES` | no | 8, 5 | Account lockout. |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | no | none | Creates the first administrator at startup if no users exist. Remove after the first start. |
| `COOKIE_SECURE` | no | `true` in compose | Send the session cookie only over HTTPS. Set `false` **only** to try the stack on `http://localhost`. |
| `ML_RESOURCES_HOST_DIR` | **yes** | none | Host folder with the model resources (section 1.1), mounted read-only as `/resources`. |
| `WITH_MEDIA` | no | `true` | Build argument. `false` omits OCR, audio and language ID. |
| `URL_CHECKS_ENABLED` | no | false | `true` lets users opt in, per job, to live header-only URL checks (redirect chain and TLS certificate). The server then makes outbound requests to addresses found in evidence: it only contacts public addresses on ports 80/443, but decide this deliberately. |
| `UPLOAD_RETENTION_DAYS` | no | 0 | `0` keeps everything. `N` deletes finished jobs and their evidence files older than N days (checked at start and every 6 hours). |
| `AUDIT_RETENTION_DAYS` | no | 0 | Same for the audit log. |
| `REPORT_RETENTION_DAYS` | no | 0 | Deletes citizen reports (including contact details) older than this many days. Set it once the district office has agreed a retention period, and state it on the privacy page. |
| `APP_BACKEND_URL` | no | `http://backend:8000` | Frontend **build** argument: where the Next.js server proxies `/api/*`. Rebuild the frontend after changing it. |
| `MAX_CONCURRENT_ANALYSES`, `JOB_MAX_WORKERS` | no | 2, 2 | Concurrent model runs and background workers. Raise after measuring. |
| `APP_ENV` | no | `production` in compose | `development` only on a developer machine. |

Other backend settings (upload and text size limits, rate limit, job attempts) and their defaults are in `backend/app/core/config.py`. Running the backend directly on a host instead of in Docker also needs `DATABASE_URL`, `ML_RESOURCES_DIR` and, optionally, `FRONTEND_ORIGIN` (used only if a browser calls the backend directly across origins).

---

## 4. How the pieces connect

```text
Browser --HTTPS--> nginx
                    |-- /api/  -> backend  127.0.0.1:8000 --> PostgreSQL (compose network only)
                    |                                    \--> /data/uploads (volume), /resources (read-only)
                    \-- /      -> frontend 127.0.0.1:3000   (its own /api proxy is a fallback)
```

- **One origin.** The browser only ever calls `https://your-domain/api/v1/...`. Authentication is an **HTTP-only, SameSite=Strict session cookie** set by the backend, so scripts on the page cannot read it, and every state-changing request must also carry the header `X-Satark-CSRF: 1` (the frontend adds it).
- **nginx sends `/api/` straight to the backend** so the audit log and rate limiter see real client addresses. The frontend container can also proxy `/api` itself (no nginx needed for a quick trial), but then the backend sees the proxy's address.
- **`X-Forwarded-For`** is *set* by nginx (not appended) so a client cannot forge its address; the backend runs with `--proxy-headers` and is reachable only from loopback.
- **Request flow for analysis:** the frontend submits `POST /api/v1/jobs` with an `Idempotency-Key`, then polls `GET /api/v1/jobs/{id}` until it finishes. Images and audio are previewed from `GET /api/v1/jobs/{id}/evidence` (owner or admin only).
- **Direct cross-origin API calls are not supported** by the frontend (it relies on the cookie being same-origin). To host the frontend elsewhere, make that host proxy `/api` to the backend (Vercel can do this with a rewrite).

---

## 5. Hostinger VPS (primary target)

Plan: 16 GB RAM, 4 vCPU, 120 GB disk, **Ubuntu 24.04** (**Verify** the OS in the Hostinger panel; the Docker setup is the same on other Linux images).

### 5.1 Capacity

The measured idle footprint is under 1 GB of RAM for the whole stack. The 16 GB server leaves a large margin for concurrent analyses and Whisper peaks. Start with `MAX_CONCURRENT_ANALYSES=2` and `JOB_MAX_WORKERS=2`; raise to 3 or 4 after watching `docker stats` under real use. Disk: about 8 GB for images and build cache, plus evidence and database growth; keep 30 percent free.

### 5.2 First-time server setup (as root, once)

```bash
apt update && apt -y upgrade
adduser deploy && usermod -aG sudo deploy
rsync --archive --chown=deploy:deploy ~/.ssh /home/deploy

ufw default deny incoming && ufw default allow outgoing
ufw allow OpenSSH && ufw allow 80/tcp && ufw allow 443/tcp
ufw enable

# key-only SSH (test a second session first): in /etc/ssh/sshd_config set
#   PasswordAuthentication no   and   PermitRootLogin no
systemctl restart ssh
apt -y install fail2ban unattended-upgrades

fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab

curl -fsSL https://get.docker.com | sh
usermod -aG docker deploy
```

Do not open ports 3000, 8000 or 5432; the compose file binds them to loopback anyway.

### 5.3 Code and model resources

```bash
sudo mkdir -p /srv/satark/{resources,backups} && sudo chown -R deploy:deploy /srv/satark
cd /srv/satark && git clone https://github.com/gitkrypton18/Satark-Forensics.git app
```

From the Windows PC, copy only the run-time subset (about 350 MB), for example from PowerShell:

```powershell
$src = "F:\HACKHATHONS\Resources"; $dst = "deploy@SERVER_IP:/srv/satark/resources"
ssh deploy@SERVER_IP "mkdir -p /srv/satark/resources/models /srv/satark/resources/threat_intel"
scp -r "$src\trained_models" "$src\assets" "$dst"
scp -r "$src\models\language_id" "$src\models\asr" "${dst}/models/"
scp -r "$src\threat_intel\openphish" "$src\threat_intel\public_suffix" "${dst}/threat_intel/"
```

Check on the server: `ls /srv/satark/resources/trained_models/deployment_selection.json && du -sh /srv/satark/resources`. Do **not** hand-edit the registry; the backend resolves its recorded Windows paths itself.

### 5.4 Configure

```bash
cd /srv/satark/app && cp .env.example .env && nano .env
```

Minimum for a real server:

```ini
POSTGRES_PASSWORD=<long random value>
AUTH_SECRET=<output of: openssl rand -hex 32>
ML_RESOURCES_HOST_DIR=/srv/satark/resources
COOKIE_SECURE=true
AUTH_ALLOW_SIGNUP=false
```

### 5.5 Build and start

```bash
docker compose up -d --build        # first build downloads about 3 GB and takes several minutes
docker compose ps                   # wait until all three show "healthy"
curl -s http://127.0.0.1:8000/api/v1/health/ready
```

Ready means HTTP 200 with `database.ok` and `model_registry.ok` true ("10 classifiers loaded"). The backend needs about 20 seconds to load the models; a 503 names the failing check.

### 5.6 TLS and nginx

Point a DNS A record for your domain at the server first.

```bash
sudo apt -y install nginx certbot python3-certbot-nginx
sudo cp /srv/satark/app/deploy/nginx/satark.conf /etc/nginx/sites-available/satark
sudo sed -i 's/app.example.com/YOUR.DOMAIN/g' /etc/nginx/sites-available/satark
sudo ln -s /etc/nginx/sites-available/satark /etc/nginx/sites-enabled/
sudo certbot --nginx -d YOUR.DOMAIN    # issues the certificate and adds the ssl_certificate lines and renewal
sudo nginx -t && sudo systemctl reload nginx
```

`deploy/nginx/satark.conf` redirects HTTP to HTTPS, sets security headers, allows 30 MB request bodies, routes `/api/` to the backend with the real client address, and rate-limits sign-in (one attempt per 6 seconds per address, bursts of 5). It uses the `listen 443 ssl http2;` form that nginx 1.24 (Ubuntu 24.04) accepts; newer nginx versions only print a deprecation warning.

### 5.7 First start

Open `https://YOUR.DOMAIN`, register the first account (it becomes the administrator), then create investigator accounts from **Investigators**. Sign-up closes automatically. If you prefer not to register in the browser, set `ADMIN_USERNAME` and `ADMIN_PASSWORD` for the first start only, then remove them from `.env`.

### 5.8 Backups

```bash
crontab -e   # as deploy
0 2 * * * /srv/satark/app/deploy/backup.sh >> /srv/satark/backups/backup.log 2>&1
```

`deploy/backup.sh` writes a compressed database dump and an archive of the evidence volume to `/srv/satark/backups` (owner-only permissions), checks both are readable, and deletes copies older than 14 days (`KEEP_DAYS`). The archives contain evidence and password hashes: keep at least one copy **off the server** (rsync or rclone to another provider). Restore the database with:

```bash
docker exec satark-forensics-db-1 sh -c 'psql -U "$POSTGRES_USER" -d postgres -c "CREATE DATABASE restored"'
gunzip -c /srv/satark/backups/db-DATE.sql.gz | docker exec -i satark-forensics-db-1 sh -c 'psql -U "$POSTGRES_USER" -d restored -v ON_ERROR_STOP=1'
```

then check it before switching over. A restore of the dump was tested on 2026-10-31.

### 5.9 Update and rollback

```bash
cd /srv/satark/app && git pull
docker compose up -d --build
curl -s http://127.0.0.1:8000/api/v1/health/ready
```

Rollback: `git checkout <previous-commit>` and repeat. Database changes so far are additive and created idempotently at startup; there is no migration tool yet, so take a backup before upgrading across a schema change. **Never run `docker compose down -v` in production**: it deletes the database and evidence volumes.

### 5.10 Operations

- Logs: `docker compose logs --tail=200 backend` (rotated at 10 MB x 5).
- Resources: `docker stats`, `df -h`, `free -h`.
- Uptime: monitor `https://YOUR.DOMAIN/api/v1/health/ready` externally and alert on anything but 200.
- Evidence retention is off by default (`UPLOAD_RETENTION_DAYS=0`). Decide a retention period before real casework and record it.

---

## 6. AWS

### 6.1 Option A: one EC2 instance (same as the Hostinger layout)

1. A 4 vCPU / 16 GB class instance (for example the `m6i.xlarge` or `t3.xlarge` family; check current availability and price), Ubuntu 24.04, 100 GB gp3 volume, an Elastic IP.
2. Security group: inbound 22 (your IP only), 80 and 443 (public); nothing else.
3. Follow [section 5](#5-hostinger-vps-primary-target) from 5.2 onward unchanged. Back up with EBS snapshots (Data Lifecycle Manager) plus `deploy/backup.sh` to S3 (`aws s3 sync`).

### 6.2 Option B: managed services

| Need | Service | Notes |
|---|---|---|
| Database | RDS for PostgreSQL | Pick an engine version that supports **pgvector** (**Verify**); run `CREATE EXTENSION vector;`. Private subnet, security group open only to the backend. Multi-AZ and automated backups for production. Set `DATABASE_URL` for the backend. |
| Backend | ECS on Fargate (or the EC2 instance) | Image from ECR (`backend/Dockerfile`, repository root as context). Needs 2 vCPU / 4+ GB to start; **measure** before settling. Model resources via an EFS volume mounted read-only at `/resources`. Keep one task (see the single-process caveat). |
| Evidence | EFS (today) or S3 | The backend writes evidence to a directory (`UPLOAD_DIR`). S3 would need a storage backend in the code: **not built**. EFS works unchanged. |
| Frontend | The same container behind the load balancer | Build argument `APP_BACKEND_URL` points to the backend service. |
| TLS and routing | Application Load Balancer + ACM certificate | Route `/api/*` to the backend and the rest to the frontend; idle timeout above 60 s; the ALB sets `X-Forwarded-For`. |
| Secrets | Secrets Manager or SSM Parameter Store | `AUTH_SECRET`, `POSTGRES_PASSWORD`, `DATABASE_URL`. Never bake secrets into images. |
| Logs and alarms | CloudWatch | Alarm on 5xx rate, memory and disk. |

---

## 7. Free-tier deployment (demos and the frontend)

**Verify every limit on the provider's current pricing page.** Free plans change often.

| Platform | Good for | Not good for |
|---|---|---|
| **Vercel (Hobby)** | The Next.js frontend, with `APP_BACKEND_URL` set to the public API URL in the build environment so Vercel proxies `/api` to your server. The browser stays on one origin, so the cookie session works. | The backend (not a place for long-running Python with large models). Hobby is meant for non-commercial use. |
| **Render (free web service)** | A small demo service. | The full backend: free instances have about 512 MB, sleep when idle and start slowly, and the models plus Whisper will not fit. Free Postgres on Render is time-limited. |
| **Railway** | Short trials. | Permanent free hosting (credit or trial based). |
| **Neon / Supabase (free Postgres)** | A hosted free database for demos; both support `vector`. | Production evidence data. |

**Practical recommendation:** keep the backend on the Hostinger VPS and, if you want a free front door, put only the frontend on Vercel. The text-only backend (`WITH_MEDIA=false`) idles below 1 GB but still loads ten models; **measure** before promising it on a small plan.

---

## 8. Database and storage

**Tables** (created by `data/init.sql` on first volume creation, and idempotently by the backend at startup): `analysis_jobs` (requests, results, owner, status, idempotency key), `users` (roles, password hashes, token version) and `audit_log` (append-only action trail). There is no migration tool yet.

- The database is never exposed beyond loopback and the compose network.
- `pgdata` and uploads are named volumes; `docker compose down -v` deletes them.
- **Evidence files** are stored under `/data/uploads` named by SHA-256, so the client's filename never touches the disk. They are served back only to the owner and administrators, with a fixed content type (images and audio inline, documents as downloads), `nosniff` and a sandboxing CSP. Every view is audited.
- **Retention** is optional and off by default. When enabled it deletes finished jobs older than N days, deletes their evidence files unless another job still uses the same file, never touches paths outside the evidence directory, and removes abandoned partial uploads. Audit entries are retained separately.

---

## 9. Authentication and authorization

- **Accounts:** PostgreSQL table; roles `admin` and `analyst`; PBKDF2-HMAC-SHA256 (210,000 iterations, per-user salt); minimum length 10.
- **Sessions:** an HTTP-only, `SameSite=Strict` cookie (`Secure` when `COOKIE_SECURE=true`) holding a signed token. Each token carries the user's `token_version`; changing a password or disabling an account invalidates every earlier session at once. Sign-out clears the cookie.
- **CSRF:** cookie sessions must send `X-Satark-CSRF: 1` on state-changing requests; bearer-token API clients are exempt (a browser cannot attach a bearer header cross-site).
- **Throttling:** per-username lockout after repeated failures (in memory, per process) and the nginx limit on the sign-in route.
- **First start:** the first registered account becomes `admin`; sign-up then closes. Admins create further accounts and can disable them.
- **Ownership:** a job and its evidence belong to the submitter; other investigators get 404; administrators can see all.
- **Audit log:** sign-ins, failed sign-ins (username only, never the password), registrations, password changes, account changes, job submissions and evidence views. Administrators read it at **Audit Log**.
- **Not built:** refresh tokens, password-reset email, multi-factor authentication, shared lockout state across processes.

---

## 10. Pre-launch checklist

- [ ] `.env` has strong unique `POSTGRES_PASSWORD` and `AUTH_SECRET`; it is not committed
- [ ] `AUTH_ALLOW_SIGNUP=false`; `COOKIE_SECURE=true`; bootstrap `ADMIN_*` variables removed
- [ ] Firewall allows only 22, 80, 443; SSH is key-only
- [ ] HTTPS certificate issued and renewing; HTTP redirects to HTTPS
- [ ] From outside the server, ports 3000, 8000 and 5432 are closed
- [ ] `docker compose ps` shows all three healthy; `/api/v1/health/ready` returns 200 through the public URL
- [ ] The full [smoke checklist](../tests/SMOKE_TESTS.md) passes on the server
- [ ] Backup cron installed, one restore tested, one copy kept off the server
- [ ] External uptime monitor on the readiness URL
- [ ] Evidence retention period decided and `UPLOAD_RETENTION_DAYS` set accordingly
- [ ] Every page states that results are research assessments requiring human review

---

## 11. Troubleshooting

| Symptom | Likely cause | Check |
|---|---|---|
| Backend never becomes healthy | Models still loading (about 20 s), or the resource folder is wrong | `docker compose logs backend`; confirm `/resources/trained_models/deployment_selection.json` exists in the container |
| `/health/ready` 503, `model_registry` false | Missing or incomplete resource folder, wrong library versions | The detail names the failure; compare against section 1.1 |
| `/health/ready` 503, `database` false | Wrong password or the database is not healthy | `docker compose ps`; the compose file builds `DATABASE_URL` from `POSTGRES_*` |
| Backend exits at start in production | `AUTH_SECRET` missing or shorter than 32 characters | Startup log |
| Signed in but immediately signed out | `COOKIE_SECURE=true` on plain HTTP, or the site is served over two origins | Use HTTPS; keep one origin |
| 403 "Missing CSRF header" | A script is calling the API with the cookie but without the header | Add `X-Satark-CSRF: 1`, or use a bearer token |
| 413 on upload | nginx `client_max_body_size` or the 25 MB cap | `deploy/nginx/satark.conf`; `MAX_UPLOAD_BYTES` |
| 429 on sign-in | The nginx limit or account lockout | Wait; `AUTH_LOCK_MINUTES` |
| Every user shows the same address in the audit log | `/api/` is going through the frontend proxy instead of straight to the backend | Use the supplied nginx config |
| OCR or audio jobs fail | Built with `WITH_MEDIA=false`, or resource files missing | Rebuild with `WITH_MEDIA=true`; check `assets/ocr` and `models/asr` |
| Language shows as unavailable | `models/language_id/lid.176.ftz` missing | Copy it (section 5.3) |
| Jobs stay queued after a restart | The database was unavailable at startup | Startup log; queued jobs resume when the backend starts with a reachable database |
| A Windows-hosted backend is very slow | `localhost` in `DATABASE_URL` (about 2 s per connection) | Use `127.0.0.1` |

---

## 12. CI/CD preparation (commands verified; no pipeline exists yet)

These ran in a fresh virtual environment with **no model resources and no database**:

```bash
pip install -r ml/requirements.txt -r backend/requirements.txt   # Python 3.13
(cd backend && pytest -q)    # 82 passed, 6 skipped (resource- and database-backed tests skip)
(cd ml && pytest -q)         # 93 passed, 8 skipped

cd frontend && npm ci && npx tsc --noEmit && npx eslint . && APP_BACKEND_URL=http://backend:8000 npm run build

docker build -f backend/Dockerfile -t satark-backend .          # repository root as context; --build-arg WITH_MEDIA=false for a lean image
docker build --build-arg APP_BACKEND_URL=http://backend:8000 -t satark-frontend frontend
docker compose config -q                                         # needs POSTGRES_PASSWORD, AUTH_SECRET, ML_RESOURCES_HOST_DIR set
```

- Tests that need PostgreSQL (job store, user store, end-to-end flow, retention) run when `SFIC_TEST_DATABASE_URL` points at a disposable database (use `127.0.0.1`); use a `pgvector/pgvector:pg17` service container. With it, and the real resources, the backend suite is 88 passed. Tests that need the resource folder run when `SATARK_RESOURCE_ROOT` points at it.
- Keep model files, datasets and `.env` out of the repository and out of CI. Production takes the models from a mounted folder (section 5.3).
- The saved models pin the SHA-256 of files under `ml/src`. `.gitattributes` forces LF line endings so a Windows checkout cannot change those bytes.
- Pin the Docker base images (`python:3.13-slim`, `node:22-alpine`) by digest once a release process exists.

---

## 13. How to keep this document current

When a change affects deployment, update in the same commit: the [status table](#2-deployment-readiness), the [variables](#3-environment-variables) if a setting changed, the relevant provider section, and the [change log](#14-change-log). Mark a step verified only after running it, and say where (dev PC, Hostinger, AWS, free tier).

## 14. Change log

| Date | Change | Verified where |
|---|---|---|
| 2026-10-31 | Document created. Backend jobs and risk fusion implemented; Linux container, authentication and TLS not. | Dev PC (Windows host) |
| 2026-10-31 | Backend authentication added (users, tokens, roles, job ownership). | Dev PC (66 backend tests; live run on PostgreSQL) |
| 2026-10-31 | Frontend replaced with the Trinetra-based Satark interface; same-origin `/api` proxy; `APP_BACKEND_URL` build argument. | Dev PC (production build; real-browser run) |
| 2026-10-31 | Repository prepared for CI: unused frontend code removed, `ml/requirements.txt` added, test paths configurable. | Clean virtual environment |
| 2026-10-31 | **Deployment hardening.** Registry paths resolved relative to the registry folder; system tesseract/ffmpeg and in-process fastText on Linux; multi-stage backend image and standalone frontend image; compose bound to loopback with health checks, restart policies and secrets required; cookie sessions with CSRF protection replace `localStorage` tokens; audit log; evidence preview endpoint; optional retention; responsive layout and accessibility fixes; nginx config and backup script; README, smoke checklist and documentation status notes rewritten. All blockers B1-B7 resolved. | Dev PC with Docker Desktop (Linux containers against the real resources; real-browser run; nginx 1.24 config test; backup and restore test; fresh-environment test run) |

## Production settings added in the hardening pass

| Variable | Default | Purpose |
|---|---|---|
| `ANALYSIS_TIMEOUT_SECONDS` | 25 | Time limit for one public check; exceeded gives HTTP 504 |
| `RESULT_CACHE_MAX` | 2000 | Entries in the in-memory repeat-check cache; `0` turns it off |
| `RESULT_CACHE_TTL_SECONDS` | 600 | How long a cached answer lives |
| `MAX_CONCURRENT_ANALYSES` | 4 | Simultaneous analyses per worker |
| `RATE_LIMIT_REQUESTS` / `RATE_LIMIT_WINDOW_SECONDS` | 20 / 60 | Per-address limit on public endpoints. Raise for a shared network or an inbox-scan heavy pilot; the batch endpoint counts 25 items as one hit |

Operations: probe `GET /api/v1/health/live` for liveness and `/health/ready` for readiness (models plus database). Read latency and errors from `/api/v1/health/metrics` with an administrator session, and from the JSON access log (`sfic.access` logger, one line per request with its request ID). Models are loaded and warmed at start-up, so allow about 20 to 30 seconds before `ready`. Behind a reverse proxy, forward the client address so the rate limit sees real clients, and terminate HTTPS there; the Android release build and the extension's non-local setting both require `https://`.

Back up the PostgreSQL volume (`pg_dump`) and keep the model resources folder read-only. Roll back by redeploying the previous image tag; the schema changes in this pass were additive (none).
