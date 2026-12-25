"""Principals, scopes and immutable configuration."""

from alembic import op

from flightrec.db.v1 import CONTROL, IMMUTABLE, metadata

revision = "0001"
down_revision = None


def upgrade() -> None:
    metadata.create_all(op.get_bind(), tables=list(CONTROL), checkfirst=False)
    op.execute("""CREATE FUNCTION flightrec_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        RAISE EXCEPTION 'immutable record' USING ERRCODE = '23514';
    END
    $$""")
    for table in IMMUTABLE:
        op.execute(
            f"CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON {table.name} "
            "FOR EACH ROW EXECUTE FUNCTION flightrec_immutable()"
        )


def downgrade() -> None:
    raise RuntimeError("No destructive downgrade. Restore the verified pre-upgrade backup.")
