"""Allow only the deterministic removal of tombstoned payloads."""

from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION flightrec_strip(window_data jsonb)
        RETURNS jsonb LANGUAGE sql IMMUTABLE STRICT AS $$
            SELECT jsonb_set(window_data, '{probes}', (
                SELECT jsonb_object_agg(key, value ||
                    '{"sample_ids":[],"values":{}}'::jsonb)
                FROM jsonb_each(window_data->'probes')
            ))
        $$
    """)
    op.execute("""
        CREATE FUNCTION flightrec_retention_guard() RETURNS trigger
        LANGUAGE plpgsql SET search_path FROM CURRENT AS $$
        DECLARE
            target uuid;
            section text;
            allowed jsonb;
        BEGIN
            IF TG_OP <> 'UPDATE' THEN
                RAISE EXCEPTION 'immutable evidence';
            END IF;
            IF (to_jsonb(NEW) - 'payload') IS DISTINCT FROM (to_jsonb(OLD) - 'payload') THEN
                RAISE EXCEPTION 'immutable metadata';
            END IF;
            IF TG_TABLE_NAME = 'comparisons' THEN
                allowed := OLD.payload;
                FOREACH section IN ARRAY ARRAY['baseline','candidate'] LOOP
                    target := (OLD.payload->section->>'run')::uuid;
                    IF NEW.payload->section IS DISTINCT FROM OLD.payload->section
                        AND EXISTS (SELECT 1 FROM tombstones
                        WHERE project_id=OLD.project_id AND run_id=target) THEN
                        allowed := jsonb_set(allowed, ARRAY[section],
                            flightrec_strip(OLD.payload->section));
                    END IF;
                END LOOP;
            ELSE
                IF TG_TABLE_NAME = 'observations' THEN
                    target := OLD.run_id;
                ELSE
                    SELECT run_id INTO target FROM observations
                    WHERE project_id=OLD.project_id AND id=OLD.observation_id;
                END IF;
                IF EXISTS (SELECT 1 FROM tombstones
                    WHERE project_id=OLD.project_id AND run_id=target) THEN
                    allowed := '{}'::jsonb;
                END IF;
            END IF;
            IF allowed IS NULL OR NEW.payload IS DISTINCT FROM allowed
                OR NEW.payload = OLD.payload THEN
                RAISE EXCEPTION 'immutable evidence';
            END IF;
            RETURN NEW;
        END $$;
    """)
    for name in ("observations", "feature_results", "contract_results", "comparisons"):
        op.execute(f"DROP TRIGGER immutable ON {name}")
        op.execute(
            f"CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON {name} "
            "FOR EACH ROW EXECUTE FUNCTION flightrec_retention_guard()"
        )


def downgrade() -> None:
    raise RuntimeError("Restore an isolated backup and reapply withdrawals")
