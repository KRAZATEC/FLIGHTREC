"""Additive investigation tables. Migrations select explicit subsets."""

import sqlalchemy as sa

from flightrec.db.v1 import link, scoped, timestamp
from flightrec.db.v1 import metadata as metadata
from flightrec.db.v2 import body
from flightrec.db.v3 import ADDITIONS as PRIOR

graphs = scoped(
    "graph_revisions",
    *link("suite_revision_id", "suite_revisions"),
    *link("endpoint_id", "endpoints"),
    body(),
)
cases = scoped(
    "incidents",
    sa.Column("key", sa.String(64), nullable=False),
    sa.Column("state", sa.String(20), nullable=False),
    *link("comparison_id", "comparisons"),
    body(),
)
ledger = scoped(
    "ledger",
    sa.Column("seq", sa.BigInteger, nullable=False),
    sa.Column("digest", sa.String(64), nullable=False),
    body(),
    sa.UniqueConstraint("project_id", "seq"),
)
transitions = scoped(
    "incident_events",
    *link("incident_id", "incidents"),
    *link("comparison_id", "comparisons"),
    body(),
)
FORENSICS = (graphs, cases, ledger, transitions)
schedules = scoped(
    "schedules",
    *link("baseline_id", "baselines"),
    sa.Column("enabled", sa.Boolean, nullable=False),
    sa.Column("expires_at", timestamp, nullable=False),
    body(),
)
slots = scoped(
    "schedule_slots",
    *link("schedule_id", "schedules"),
    *link("run_id", "runs", nullable=True),
    sa.Column("slot", timestamp, nullable=False),
    sa.UniqueConstraint("project_id", "schedule_id", "slot"),
    body(),
)
tombstones = scoped(
    "tombstones", *link("run_id", "runs"), sa.UniqueConstraint("project_id", "run_id"), body()
)
OPS = (schedules, slots, tombstones)
REGISTERED = PRIOR + FORENSICS + OPS
