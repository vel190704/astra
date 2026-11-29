"""Shared fixtures. Network access is blocked by pytest-socket (see pyproject addopts);
we also switch off Astropy's own download machinery so nothing even tries.

Database tests run against ASTRA_TEST_DATABASE_URL. The schema is rebuilt from the Alembic
migrations once per session; each test runs inside a transaction that is rolled back."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from astropy.utils import iers
from astropy.utils.data import conf as astropy_data_conf
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, create_engine, pool
from sqlalchemy.orm import Session, sessionmaker

from astra_api.core.config import get_settings
from astra_api.main import create_app

iers.conf.auto_download = False
iers.conf.auto_max_age = None
astropy_data_conf.allow_internet = False

BACKEND_DIR = Path(__file__).resolve().parents[1]


def alembic_config(connection: Connection) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.attributes["connection"] = connection
    return cfg


@pytest.fixture(scope="session")
def db_engine() -> Iterator[Engine]:
    engine = create_engine(get_settings().test_database_url, poolclass=pool.NullPool)
    with engine.begin() as conn:
        cfg = alembic_config(conn)
        command.downgrade(cfg, "base")
        command.upgrade(cfg, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def db_connection(db_engine: Engine) -> Iterator[Connection]:
    with db_engine.connect() as conn:
        outer = conn.begin()
        yield conn
        outer.rollback()


@pytest.fixture
def db_session(db_connection: Connection) -> Iterator[Session]:
    with Session(bind=db_connection, join_transaction_mode="create_savepoint") as session:
        yield session


@pytest.fixture
def app(db_connection: Connection) -> FastAPI:
    application = create_app()
    application.state.sessionmaker = sessionmaker(
        bind=db_connection, join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    return application


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c
