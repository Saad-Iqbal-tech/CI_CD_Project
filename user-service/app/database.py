"""Database engine and per-request session."""
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import database_url

SCHEMA = "taskflow_users"


class Base(DeclarativeBase):
    pass


def make_engine(url):
    if make_url(url).get_backend_name() == "sqlite":
        # Unit tests only. SQLite has no schemas, so drop the schema name.
        from sqlalchemy.pool import StaticPool

        return create_engine(
            url,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            execution_options={"schema_translate_map": {SCHEMA: None}},
        )
    # Small pool: up to 5 replicas x 10 connections stays below PostgreSQL's
    # default limit of 100. pool_pre_ping reconnects after a database restart.
    return create_engine(
        url,
        pool_size=5,
        max_overflow=5,
        pool_timeout=5,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 3},
    )


engine = make_engine(database_url())
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
