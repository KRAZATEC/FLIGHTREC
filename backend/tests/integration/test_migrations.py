import sqlalchemy as sa
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from flightrec.db.config import HEAD
from flightrec.db.v4 import metadata


def test_fresh_schema(db: sa.Connection) -> None:
    assert db.scalar(sa.text("SELECT version_num FROM alembic_version")) == HEAD
    assert set(sa.inspect(db).get_table_names()) == set(metadata.tables) | {"alembic_version"}
    assert not compare_metadata(MigrationContext.configure(db), metadata)


def test_upgrade_preserves_rows(migrated: sa.Connection) -> None:
    assert migrated.scalar(sa.text("SELECT version_num FROM alembic_version")) == HEAD
    assert migrated.scalar(sa.text("SELECT count(*) FROM principals")) == 1
    assert migrated.scalar(sa.text("SELECT count(*) FROM comparisons")) == 0
