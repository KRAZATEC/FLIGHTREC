"""Freeze comparisons and audit review history."""

from alembic import op

from flightrec.db.v4 import FORENSICS, OPS, metadata

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    metadata.create_all(op.get_bind(), tables=list(FORENSICS + OPS), checkfirst=False)
    for name in (
        "comparisons",
        "graph_revisions",
        "ledger",
        "incident_events",
        "schedule_slots",
        "tombstones",
    ):
        op.execute(
            f"CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON {name} "
            "FOR EACH ROW EXECUTE FUNCTION flightrec_immutable()"
        )


def downgrade() -> None:
    raise RuntimeError("Restore a verified earlier backup")
