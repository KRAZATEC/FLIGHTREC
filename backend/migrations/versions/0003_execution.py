"""Persistent attempt accounting, explicit baseline pointers and immutable snapshots."""

from alembic import op

from flightrec.db.v3 import ADDITIONS, metadata

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    metadata.create_all(op.get_bind(), tables=list(ADDITIONS), checkfirst=False)
    for name in (
        "execution_plans",
        "observations",
        "contract_results",
        "feature_results",
        "baseline_events",
    ):
        op.execute(
            f"CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON {name} "
            "FOR EACH ROW EXECUTE FUNCTION flightrec_immutable()"
        )
    op.execute("""CREATE TRIGGER protect_snapshot BEFORE UPDATE OF id, project_id,
                actor_id, created_at, schema_version, payload, expires_at, run_id OR DELETE
                ON baselines FOR EACH ROW EXECUTE FUNCTION flightrec_immutable()""")
    op.execute("""CREATE TRIGGER protect_plan BEFORE UPDATE OF id, project_id, actor_id,
                plan_id, kind, idempotency_key, created_at ON runs
                FOR EACH ROW EXECUTE FUNCTION flightrec_immutable()""")


def downgrade() -> None:
    raise RuntimeError("Restore the verified pre-upgrade backup")
