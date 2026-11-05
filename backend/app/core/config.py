from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ML_DIR = Path(__file__).resolve().parents[3] / "ml"


class Settings(BaseSettings):
    app_env: str = "development"
    log_level: str = "INFO"
    # No default: credentials come from the environment only.
    database_url: str | None = None

    # Fixed, operator-configured locations. Requests can never change these.
    ml_resources_dir: Path | None = None
    ml_source_dir: Path = REPO_ML_DIR
    preload_models: bool = True

    frontend_origin: str = "http://localhost:3000"
    max_upload_bytes: int = 10 * 1024 * 1024
    max_audio_upload_bytes: int = 25 * 1024 * 1024
    max_text_chars: int = 100_000
    rate_limit_requests: int = 20
    rate_limit_window_seconds: int = 60
    max_concurrent_analyses: int = 4
    analysis_timeout_seconds: int = 25
    media_timeout_seconds: int = 90          # screenshots, PDFs and audio take longer than text
    batch_timeout_seconds: int = 60          # one budget for a whole check-batch request
    # Cost budgets read from the file header, on top of the byte limits above.
    max_image_pixels: int = 40_000_000
    max_pdf_pages: int = 50
    max_audio_seconds: int = 600
    max_concurrent_media: int = 1            # media analyses running at once (resident threads)
    media_queue: int = 3                     # further media requests allowed to wait; beyond that: 503
    result_cache_ttl_seconds: int = 600
    result_cache_max: int = 2000
    # Original evidence for background file jobs, named by SHA-256. Outside the web root.
    upload_dir: Path = REPO_ML_DIR.parent / "data" / "local" / "uploads"
    job_max_workers: int = 2
    job_max_queue: int = 100                 # jobs handed to worker threads at once; the rest wait in the database
    job_max_backlog: int = 1000              # queued plus running jobs allowed before new ones are refused
    job_max_attempts: int = 2
    # Live, header-only URL checks (redirects, certificate). Off unless the operator enables it; a user must also opt in per job.
    url_checks_enabled: bool = False
    # The no-login Check page and its anonymous usage counts.
    public_check_enabled: bool = True
    # Marks a deployment that runs on synthetic demonstration data; the interface shows a permanent notice.
    demo_mode: bool = False

    # Authentication. auth_secret is required when app_env == "production".
    auth_secret: str | None = None
    auth_token_ttl_hours: int = 12
    # The first account (admin) can always register; later accounts need this or an admin.
    auth_allow_signup: bool = False
    auth_min_password_length: int = 10
    auth_max_failed_logins: int = 8
    auth_lock_minutes: int = 5
    # Session cookie. Secure should be true wherever the site is served over HTTPS (production).
    cookie_name: str = "satark_session"
    cookie_secure: bool = False
    # 0 keeps everything. When set, finished jobs (and their stored evidence files) older than this are purged.
    upload_retention_days: int = 0
    audit_retention_days: int = 0
    report_retention_days: int = 0   # 0 keeps citizen reports; set after the office agrees a retention period
    admin_username: str | None = None
    admin_password: str | None = None

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
