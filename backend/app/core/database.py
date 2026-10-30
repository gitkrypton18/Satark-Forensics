import psycopg

from app.core.config import settings


def connect() -> psycopg.Connection:
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is not configured")
    return psycopg.connect(settings.database_url, connect_timeout=3)


def check_database() -> tuple[bool, str]:
    """Read-only connectivity probe."""
    try:
        with connect() as connection:
            connection.execute("SELECT 1")
    except (psycopg.Error, RuntimeError) as error:
        return False, str(error) if isinstance(error, RuntimeError) else type(error).__name__
    return True, "ok"
