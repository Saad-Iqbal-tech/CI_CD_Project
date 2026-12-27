"""Configuration, read only from environment variables."""
import os

from sqlalchemy import URL


def database_url() -> str | URL:
    """DATABASE_URL wins if set; otherwise the URL is built from POSTGRES_*."""
    explicit = os.getenv("DATABASE_URL")
    if explicit:
        return explicit
    return URL.create(
        "postgresql+psycopg",
        username=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        database=os.getenv("POSTGRES_DB", "taskflow"),
    )


SERVICE_NAME = "task-service"
APP_VERSION = os.getenv("APP_VERSION", "dev")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "http://user-service:8002").rstrip("/")
USER_SERVICE_TIMEOUT_SECONDS = float(os.getenv("USER_SERVICE_TIMEOUT_SECONDS", "3"))
