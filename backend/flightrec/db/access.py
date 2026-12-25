"""Scope checks and token lifecycle. Only digests of high-entropy tokens enter SQL."""

import hashlib
import re
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

import sqlalchemy as sa

from flightrec.db.config import Profile
from flightrec.db.v1 import audit, memberships, principals, projects, tokens

type Role = Literal["admin", "editor", "viewer"]


class Denied(Exception):
    def __init__(self, status: int = 404) -> None:
        self.status = status
        super().__init__("access denied")


@dataclass(frozen=True)
class Identity:
    principal: UUID
    project: UUID | None
    token_id: UUID
    expires_at: datetime
    profile: Profile


@dataclass(frozen=True)
class Scope:
    project: UUID
    actor: UUID
    role: Role

    def require(self, *roles: Role) -> None:
        if self.role not in roles:
            raise Denied(403)

    def record(self, conn: sa.Connection, action: str, resource: UUID) -> None:
        conn.execute(
            audit.insert().values(
                id=uuid4(),
                actor_id=self.actor,
                project_id=self.project,
                action=action,
                resource_id=resource,
            )
        )


def digest(profile: Profile, value: str) -> bytes:
    return hashlib.sha256((profile + ":" + value).encode()).digest()


def issue(
    conn: sa.Connection,
    profile: Profile,
    principal: UUID,
    issuer: UUID,
    project: UUID | None,
    expires: datetime,
) -> tuple[UUID, str]:
    key = "fr_" + secrets.token_urlsafe(32)
    token_id = uuid4()
    conn.execute(
        tokens.insert().values(
            id=token_id,
            profile=profile,
            principal_id=principal,
            issued_by=issuer,
            project_id=project,
            digest=digest(profile, key),
            expires_at=expires,
        )
    )
    return token_id, key


def bootstrap(conn: sa.Connection, mode: Profile, *, rotate: bool = False) -> str:
    """Local operator only. Serialize issuance and invalidate previous operator keys."""
    conn.execute(sa.text("SELECT pg_advisory_xact_lock(1875521)"))
    principal = conn.scalar(sa.select(principals.c.id).where(principals.c.operator))
    if principal is None and not rotate:
        principal = uuid4()
        conn.execute(principals.insert().values(id=principal, operator=True))
    elif principal is not None and rotate:
        conn.execute(
            tokens.update()
            .where(tokens.c.principal_id == principal, tokens.c.revoked_at.is_(None))
            .values(revoked_at=sa.func.now())
        )
    else:
        raise ValueError("operator state does not match requested operation")
    return issue(
        conn, mode, principal, principal, None, datetime.now(UTC) + timedelta(days=30)
    )[1]


def authenticate(conn: sa.Connection, mode: Profile, key: str) -> Identity:
    if not re.fullmatch(r"fr_[A-Za-z0-9_-]{43}", key):
        raise Denied(401)
    stmt = (
        sa.select(tokens.c.id, tokens.c.principal_id, tokens.c.project_id, tokens.c.expires_at)
        .join(principals, principals.c.id == tokens.c.principal_id)
        .where(
            tokens.c.profile == mode,
            tokens.c.digest == digest(mode, key),
            tokens.c.revoked_at.is_(None),
            tokens.c.expires_at > sa.func.clock_timestamp(),
            principals.c.active,
            principals.c.operator == tokens.c.project_id.is_(None),
        )
    )
    row = conn.execute(stmt).one_or_none()
    if row is None:
        raise Denied(401)
    return Identity(row.principal_id, row.project_id, row.id, row.expires_at, mode)


def authorize(
    conn: sa.Connection, user: Identity, project: UUID, *, write: bool = False
) -> Scope:
    if user.project not in (None, project):
        raise Denied()
    stmt = (
        sa.select(memberships.c.role)
        .join(projects, projects.c.id == memberships.c.project_id)
        .where(
            memberships.c.project_id == project,
            memberships.c.principal_id == user.principal,
            memberships.c.active,
            ~projects.c.archived,
        )
    )
    if write:
        stmt = stmt.with_for_update()
    role = conn.scalar(stmt)
    if role is None:
        raise Denied()
    return Scope(project, user.principal, role)


def grant(
    conn: sa.Connection, user: Identity, scope: Scope, role: Role, ttl: int
) -> tuple[UUID, str, datetime]:
    scope.require("admin")
    if user.project is not None and role == "admin":
        raise Denied(403)
    principal = uuid4()
    conn.execute(principals.insert().values(id=principal))
    conn.execute(
        memberships.insert().values(
            id=uuid4(), principal_id=principal, project_id=scope.project, role=role
        )
    )
    expires = min(datetime.now(UTC) + timedelta(seconds=ttl), user.expires_at)
    token_id, secret = issue(conn, user.profile, principal, scope.actor, scope.project, expires)
    scope.record(conn, "token.issue", token_id)
    return token_id, secret, expires


def revoke(conn: sa.Connection, scope: Scope, token_id: UUID) -> None:
    scope.require("admin")
    principal = conn.scalar(
        tokens.update()
        .where(
            tokens.c.project_id == scope.project,
            tokens.c.id == token_id,
            tokens.c.revoked_at.is_(None),
        )
        .values(revoked_at=sa.func.now())
        .returning(tokens.c.principal_id)
    )
    if principal is None:
        raise Denied()
    conn.execute(
        memberships.update()
        .where(
            memberships.c.project_id == scope.project, memberships.c.principal_id == principal
        )
        .values(active=False)
    )
    scope.record(conn, "token.revoke", token_id)
