"""Project-owned execution and analysis storage only."""

from alembic import op

from flightrec.db.v2 import ANALYSIS, metadata

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    metadata.create_all(op.get_bind(), tables=list(ANALYSIS), checkfirst=False)


def downgrade() -> None:
    raise RuntimeError("No destructive downgrade. Restore the verified pre-upgrade backup.")
