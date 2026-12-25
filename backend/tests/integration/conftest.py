"""Run exclusively with integration.py against loopback and a generated password."""

import os
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config


def upgrade(db: sa.Connection, target: str = "head") -> None:
    config = Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"))
    config.attributes["connection"] = db
    command.upgrade(config, target)


@pytest.fixture(scope="session")
def engine() -> Iterator[sa.Engine]:
    url = sa.URL.create(
        "postgresql+psycopg",
        username="test_owner",
        password=os.environ["FLIGHTREC_TEST_PASSWORD"],
        port=int(os.environ["FLIGHTREC_TEST_PORT"]),
        host="127.0.0.1",
        database="flightrec_test",
    )
    engine = sa.create_engine(url, hide_parameters=True)
    with engine.begin() as db:
        assert not sa.inspect(db).get_table_names()
        print("PostgreSQL", db.scalar(sa.text("SHOW server_version")))
        upgrade(db)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine: sa.Engine) -> Iterator[sa.Connection]:
    with engine.connect() as conn:
        tx = conn.begin()
        try:
            yield conn
        finally:
            tx.rollback()


@pytest.fixture
def migrated(db: sa.Connection) -> sa.Connection:
    db.exec_driver_sql("CREATE SCHEMA upgrade_test")
    db.exec_driver_sql("SET LOCAL search_path TO upgrade_test")
    upgrade(db, "0001")
    db.exec_driver_sql("INSERT INTO principals(id) VALUES(gen_random_uuid())")
    upgrade(db, "0002")
    upgrade(db)
    upgrade(db)
    return db


@pytest.fixture
def committed(engine: sa.Engine) -> Iterator[sa.Engine]:
    # Separate schema in the disposable container for real commit and reconnect tests.
    schema = "committed_" + uuid4().hex
    with engine.begin() as conn:
        conn.exec_driver_sql("CREATE SCHEMA " + schema)
    target = sa.create_engine(
        engine.url, hide_parameters=True, connect_args={"options": "-c search_path=" + schema}
    )
    with target.begin() as conn:
        upgrade(conn)
    yield target
    target.dispose()
