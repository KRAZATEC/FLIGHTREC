"""Frozen storage contracts for 0002. No execution, analysis or approval services."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from flightrec.db.v1 import CONTROL, link, scoped, timestamp
from flightrec.db.v1 import metadata as metadata


def body() -> sa.Column[dict[str, object]]:
    return sa.Column(
        "payload", JSONB, sa.CheckConstraint("jsonb_typeof(payload)='object'"), nullable=False
    )


plans = scoped(
    "execution_plans",
    *link("suite_revision_id", "suite_revisions"),
    *link("endpoint_revision_id", "endpoint_revisions"),
    sa.Column("call_cap", sa.Integer, nullable=False),
    sa.Column("token_cap", sa.BigInteger, nullable=False),
    sa.CheckConstraint("call_cap>0 AND token_cap>0"),
    body(),
)
runs = scoped(
    "runs",
    *link("plan_id", "execution_plans"),
    sa.Column("kind", sa.String(16), nullable=False),
    sa.Column("state", sa.String(24), nullable=False),
    sa.Column("idempotency_key", sa.String(128), nullable=False),
    sa.UniqueConstraint("project_id", "idempotency_key"),
    sa.CheckConstraint("kind IN ('baseline','candidate','confirm','release')"),
    sa.CheckConstraint(
        "state IN ('queued','running','completed','partial','failed',"
        "'cancelled','budget_exhausted')"
    ),
    body(),
)
sa.Index("runs_by_state", runs.c.project_id, runs.c.state, runs.c.created_at)
jobs = scoped(
    "jobs",
    *link("run_id", "runs"),
    sa.UniqueConstraint("project_id", "run_id"),
    sa.Column("lease_owner", sa.Uuid),
    sa.Column("lease_until", timestamp),
    sa.Column("generation", sa.Integer, nullable=False, server_default="0"),
    sa.CheckConstraint("generation>=0 AND (lease_owner IS NULL)=(lease_until IS NULL)"),
)
sa.Index("lease_expiry", jobs.c.project_id, jobs.c.lease_until)
observations = scoped(
    "observations",
    *link("run_id", "runs"),
    *link("probe_revision_id", "probe_revisions"),
    sa.Column("sample_index", sa.Integer, nullable=False),
    sa.CheckConstraint("sample_index>=0"),
    sa.Column("status", sa.String(24), nullable=False),
    sa.CheckConstraint(
        "status IN ('ok','transport_error','rate_limited','timeout',"
        "'provider_error','cancelled','budget_exhausted','invalid_response')"
    ),
    sa.UniqueConstraint("project_id", "run_id", "probe_revision_id", "sample_index"),
    body(),
)
features = scoped(
    "feature_results",
    *link("observation_id", "observations"),
    sa.Column("extractor_revision", sa.String(128), nullable=False),
    sa.UniqueConstraint("project_id", "observation_id", "extractor_revision"),
    body(),
)
contracts = scoped(
    "contract_results",
    *link("observation_id", "observations"),
    *link("contract_revision_id", "contract_revisions"),
    sa.Column("verdict", sa.String(16), nullable=False),
    sa.CheckConstraint("verdict IN ('pass','fail','error','not_applicable')"),
    sa.UniqueConstraint("project_id", "observation_id", "contract_revision_id"),
    body(),
)
baselines = scoped(
    "baselines",
    *link("run_id", "runs"),
    sa.Column("state", sa.String(16), nullable=False),
    sa.CheckConstraint("state IN ('draft','approved','superseded','revoked')"),
    sa.Column("expires_at", timestamp, nullable=False),
    body(),
)
comparisons = scoped(
    "comparisons",
    *link("baseline_id", "baselines"),
    *link("candidate_id", "runs"),
    sa.Column("outcome", sa.String(16), nullable=False),
    sa.CheckConstraint("outcome IN ('pass','warn','block','inconclusive')"),
    body(),
)
ANALYSIS = tuple(t for t in metadata.sorted_tables if t not in CONTROL)
