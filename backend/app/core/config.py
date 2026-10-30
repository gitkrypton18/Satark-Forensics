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
    max_concurrent_analyses: int = 2
    # Original evidence for background file jobs, named by SHA-256. Outside the web root.
    upload_dir: Path = REPO_ML_DIR.parent / "data" / "local" / "uploads"
    job_max_workers: int = 2
    job_max_attempts: int = 2

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
