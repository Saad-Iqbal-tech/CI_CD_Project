"""Every test gets empty tables.

SQLite in memory is the default, so unit tests need no server. Set
TEST_DATABASE_URL to run the same tests against a throw-away PostgreSQL
database instead (its TaskFlow tables are dropped and recreated).
"""
import os

os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL", "sqlite://")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.schema import CreateSchema

from app.database import SCHEMA, Base, SessionLocal, engine
from app.main import app


@pytest.fixture(autouse=True)
def clean_tables():
    if engine.dialect.name == "postgresql":
        with engine.begin() as connection:
            connection.execute(CreateSchema(SCHEMA, if_not_exists=True))
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
