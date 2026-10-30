import psycopg

from app.core.config import settings


def check_database() -> tuple[bool, str]:
    """Read-only connectivity probe."""
    if not settings.database_url:
        return False, "DATABASE_URL is not configured"
    try:
        with psycopg.connect(settings.database_url, connect_timeout=3) as connection:
            connection.execute("SELECT 1")
    except psycopg.Error as error:
        return False, type(error).__name__
    return True, "ok"
