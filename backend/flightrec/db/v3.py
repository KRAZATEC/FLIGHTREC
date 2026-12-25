"""Frozen Phase 3 additions."""

import sqlalchemy as sa

from flightrec.db.v1 import link, scoped
from flightrec.db.v1 import metadata as metadata
from flightrec.db.v2 import body

attempts = scoped(
    "attempts",
    *link("run_id", "runs"),
    sa.Column("slot", sa.Integer, nullable=False),
    sa.Column("number", sa.Integer, nullable=False),
    sa.Column("reserved", sa.Integer, nullable=False),
    sa.Column("used", sa.BigInteger),
    sa.Column("outcome", sa.String(32), nullable=False),
    sa.CheckConstraint(
        "slot>=0 AND number BETWEEN 1 AND 3 AND reserved>0 AND (used IS NULL OR used>=0)"
    ),
    sa.UniqueConstraint("project_id", "run_id", "slot", "number"),
)
heads = scoped(
    "baseline_heads",
    *link("baseline_id", "baselines"),
    *link("endpoint_id", "endpoints"),
    *link("suite_id", "suites"),
    sa.UniqueConstraint("project_id", "endpoint_id", "suite_id"),
)
events = scoped("baseline_events", *link("baseline_id", "baselines"), body())
ADDITIONS = (attempts, heads, events)
