"""Frozen schema for Alembic 0001. Add future changes in new migration modules."""

from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

metadata = sa.MetaData()
timestamp = sa.DateTime(timezone=True)
uid = sa.Uuid()


def common() -> list[sa.Column[Any]]:
    return [
        sa.Column("id", uid, primary_key=True),
        sa.Column(
            "schema_version",
            sa.SmallInteger,
            sa.CheckConstraint("schema_version = 1"),
            nullable=False,
            server_default="1",
        ),
        sa.Column("created_at", timestamp, nullable=False, server_default=sa.func.now()),
    ]


principals = sa.Table(
    "principals",
    metadata,
    *common(),
    sa.Column("operator", sa.Boolean, nullable=False, server_default=sa.false()),
    sa.Column("active", sa.Boolean, nullable=False, server_default=sa.true()),
)
sa.Index(
    "one_operator", principals.c.operator, unique=True, postgresql_where=principals.c.operator
)

projects = sa.Table(
    "projects",
    metadata,
    *common(),
    sa.Column("actor_id", uid, sa.ForeignKey("principals.id"), nullable=False),
    sa.Column("name", sa.String(64), nullable=False),
    sa.Column("archived", sa.Boolean, nullable=False, server_default=sa.false()),
)

memberships = sa.Table(
    "memberships",
    metadata,
    *common(),
    sa.Column("project_id", uid, sa.ForeignKey("projects.id"), nullable=False),
    sa.Column("principal_id", uid, sa.ForeignKey("principals.id"), nullable=False),
    sa.Column("role", sa.String(10), nullable=False),
    sa.Column("active", sa.Boolean, nullable=False, server_default=sa.true()),
    sa.UniqueConstraint("project_id", "principal_id"),
    sa.CheckConstraint("role IN ('admin','editor','viewer')"),
)
sa.Index("membership_access", memberships.c.principal_id, memberships.c.active)

tokens = sa.Table(
    "tokens",
    metadata,
    *common(),
    sa.Column("principal_id", uid, sa.ForeignKey("principals.id"), nullable=False),
    sa.Column("project_id", uid, sa.ForeignKey("projects.id")),
    sa.Column(
        "profile",
        sa.String(12),
        sa.CheckConstraint("profile IN ('dev','demo','production')"),
        nullable=False,
    ),
    sa.Column("issued_by", uid, sa.ForeignKey("principals.id"), nullable=False),
    sa.Column("digest", sa.LargeBinary, nullable=False, unique=True),
    sa.Column("expires_at", timestamp, nullable=False),
    sa.Column("revoked_at", timestamp),
    sa.CheckConstraint("octet_length(digest)=32 AND expires_at > created_at"),
    sa.ForeignKeyConstraint(
        ["project_id", "principal_id"], ["memberships.project_id", "memberships.principal_id"]
    ),
)
sa.Index("project_tokens", tokens.c.project_id, tokens.c.expires_at)


def link(
    field: str, target: str, nullable: bool = False
) -> tuple[sa.Column[Any], sa.ForeignKeyConstraint]:
    return (
        sa.Column(field, uid, nullable=nullable),
        sa.ForeignKeyConstraint(
            ["project_id", field], [target + ".project_id", target + ".id"]
        ),
    )


def scoped(name: str, *items: sa.Column[Any] | sa.Constraint) -> sa.Table:
    table = sa.Table(
        name,
        metadata,
        *common(),
        sa.Column("project_id", uid, sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("actor_id", uid, nullable=False),
        sa.ForeignKeyConstraint(
            ["project_id", "actor_id"], ["memberships.project_id", "memberships.principal_id"]
        ),
        sa.UniqueConstraint("project_id", "id"),
        *items,
    )
    sa.Index(name + "_timeline", table.c.project_id, table.c.created_at, table.c.id)
    return table


def revision(
    name: str, field: str, parent: str, *extra: sa.Column[Any] | sa.Constraint
) -> sa.Table:
    return scoped(
        name,
        *link(field, parent),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.CheckConstraint("digest ~ '^[0-9a-f]{64}$'"),
        sa.Column("definition", JSONB, nullable=False),
        sa.CheckConstraint("jsonb_typeof(definition)='object'"),
        sa.UniqueConstraint("project_id", field, "digest"),
        *extra,
    )


def resource(name: str) -> sa.Table:
    return scoped(
        name,
        sa.Column("name", sa.String(64), nullable=False),
        sa.UniqueConstraint("project_id", "name"),
    )


credentials = scoped(
    "credential_refs",
    sa.Column("generation", sa.Integer, nullable=False, server_default="1"),
    sa.Column("revoked_at", timestamp),
    sa.CheckConstraint("generation > 0"),
)
endpoints = resource("endpoints")
endpoint_revisions = revision(
    "endpoint_revisions",
    "endpoint_id",
    "endpoints",
    *link("credential_id", "credential_refs", True),
)
suites = resource("suites")
suite_revisions = revision("suite_revisions", "suite_id", "suites")
probe_revisions = revision(
    "probe_revisions",
    "suite_revision_id",
    "suite_revisions",
    sa.Column("position", sa.Integer, nullable=False),
    sa.CheckConstraint("position>=0"),
    sa.UniqueConstraint("project_id", "suite_revision_id", "position"),
)
contract_revisions = revision(
    "contract_revisions",
    "probe_revision_id",
    "probe_revisions",
    sa.Column("position", sa.Integer, nullable=False),
    sa.CheckConstraint("position>=0"),
    sa.UniqueConstraint("project_id", "probe_revision_id", "position"),
)
audit = scoped(
    "audit_events",
    sa.Column("action", sa.String(48), nullable=False),
    sa.Column("resource_id", uid, nullable=False),
)
CONTROL = tuple(metadata.sorted_tables)
IMMUTABLE = (endpoint_revisions, suite_revisions, probe_revisions, contract_revisions, audit)
