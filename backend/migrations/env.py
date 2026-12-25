"""Online-only PostgreSQL migrations. Database URLs never enter Alembic interpolation."""

from alembic import context
from sqlalchemy import Connection

from flightrec.db.config import database
from flightrec.db.v4 import metadata as target_metadata


def migrate(connection: Connection) -> None:
    if connection.dialect.name != "postgresql":
        raise ValueError("PostgreSQL required")
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


supplied = context.config.attributes.get("connection")
if supplied is None:
    engine = database()
    with engine.begin() as db:
        migrate(db)
    engine.dispose()
else:
    migrate(supplied)
