"""One request transaction. All child queries carry both project and resource keys."""

import json
from dataclasses import dataclass
from hashlib import sha256
from typing import Any, Literal
from uuid import UUID, uuid4

import sqlalchemy as sa

from flightrec.db import v1 as t
from flightrec.db.access import Denied, Identity, Scope
from flightrec.domain import Suite

type Kind = Literal["endpoints", "suites"]
type Body = dict[str, Any]


def fingerprint(data: Body) -> str:
    value = json.dumps(
        data, sort_keys=True, allow_nan=False, ensure_ascii=False, separators=(",", ":")
    )
    return sha256(value.encode()).hexdigest()


def create_project(db: sa.Connection, user: Identity, name: str) -> sa.RowMapping:
    if user.project is not None:
        raise Denied(403)
    project = uuid4()
    result = (
        db.execute(
            t.projects.insert()
            .values(id=project, name=name, actor_id=user.principal)
            .returning(t.projects)
        )
        .mappings()
        .one()
    )
    db.execute(
        t.memberships.insert().values(
            id=uuid4(), principal_id=user.principal, project_id=project, role="admin"
        )
    )
    Scope(project, user.principal, "admin").record(db, "project.create", project)
    return result


def list_projects(
    db: sa.Connection, user: Identity, limit: int, offset: int
) -> list[sa.RowMapping]:
    p, m = t.projects, t.memberships
    stmt = (
        sa.select(p)
        .join(m, p.c.id == m.c.project_id)
        .where(m.c.principal_id == user.principal, m.c.active, ~p.c.archived)
    )
    if user.project is not None:
        stmt = stmt.where(p.c.id == user.project)
    return list(
        db.execute(stmt.order_by(p.c.created_at, p.c.id).limit(limit).offset(offset)).mappings()
    )


@dataclass(frozen=True)
class Store:
    db: sa.Connection
    scope: Scope

    def project(self) -> sa.RowMapping:
        return (
            self.db.execute(sa.select(t.projects).where(t.projects.c.id == self.scope.project))
            .mappings()
            .one()
        )

    def edit(self, name: str | None) -> sa.RowMapping:
        self.scope.require("admin")
        p = t.projects
        patch = p.update().where(p.c.id == self.scope.project)
        patch = patch.values(archived=True) if name is None else patch.values(name=name)
        self.scope.record(
            self.db, "project.archive" if name is None else "project.rename", self.scope.project
        )
        return self.db.execute(patch.returning(p)).mappings().one()

    def add(self, table: sa.Table, **values: Any) -> sa.RowMapping:
        stmt = table.insert().values(
            id=uuid4(), project_id=self.scope.project, actor_id=self.scope.actor, **values
        )
        return self.db.execute(stmt.returning(table)).mappings().one()

    def get(self, table: sa.Table, item: UUID, **filters: UUID) -> sa.RowMapping:
        stmt = (
            sa.select(table)
            .where(table.c.project_id == self.scope.project, table.c.id == item)
            .filter_by(**filters)
        )
        row = self.db.execute(stmt).mappings().one_or_none()
        if row is None:
            raise Denied()
        return row

    def page(
        self, table: sa.Table, limit: int, offset: int, **filters: UUID
    ) -> list[sa.RowMapping]:
        stmt = (
            sa.select(table)
            .where(table.c.project_id == self.scope.project)
            .filter_by(**filters)
        )
        return list(
            self.db.execute(
                stmt.order_by(table.c.created_at.desc(), table.c.id).limit(limit).offset(offset)
            ).mappings()
        )

    def credential(self, item: UUID | None = None, *, revoke: bool = False) -> sa.RowMapping:
        self.scope.require("admin")
        c = t.credentials
        if item is None:
            row = self.add(c)
            action = "create"
        else:
            change = c.update().where(
                c.c.project_id == self.scope.project, c.c.id == item, c.c.revoked_at.is_(None)
            )
            change = (
                change.values(revoked_at=sa.func.now())
                if revoke
                else change.values(generation=c.c.generation + 1)
            )
            updated = self.db.execute(change.returning(c)).mappings().one_or_none()
            if updated is None:
                raise Denied()
            row = updated
            action = "revoke" if revoke else "rotate"
        self.scope.record(self.db, "credential." + action, row["id"])
        return row

    def resource(self, kind: Kind, item: UUID | None, name: str | None) -> UUID:
        table = t.endpoints if kind == "endpoints" else t.suites
        if item is None:
            if name is None:
                raise ValueError("name required")
            row = self.add(table, name=name)
            return UUID(str(row["id"]))
        self.get(table, item)
        return item

    def endpoint(
        self,
        definition: Body,
        credential: UUID | None,
        *,
        item: UUID | None = None,
        name: str | None = None,
    ) -> sa.RowMapping:
        self.scope.require("admin")
        if (
            credential is not None
            and self.get(t.credentials, credential)["revoked_at"] is not None
        ):
            raise Denied()
        parent = self.resource("endpoints", item, name)
        row = self.add(
            t.endpoint_revisions,
            definition=definition,
            endpoint_id=parent,
            credential_id=credential,
            digest=fingerprint(definition),
        )
        self.scope.record(self.db, "endpoint.revise", row["id"])
        return row

    def suite(
        self, suite: Suite, *, item: UUID | None = None, name: str | None = None
    ) -> sa.RowMapping:
        self.scope.require("admin", "editor")
        parent = self.resource("suites", item, name)
        definition = suite.model_dump(mode="json")
        revision = self.add(
            t.suite_revisions,
            suite_id=parent,
            definition=definition,
            digest=fingerprint(definition),
        )
        for i, probe in enumerate(definition["probes"]):
            row = self.add(
                t.probe_revisions,
                suite_revision_id=revision["id"],
                position=i,
                definition=probe,
                digest=fingerprint(probe),
            )
            for j, contract in enumerate(probe["contracts"]):
                self.add(
                    t.contract_revisions,
                    probe_revision_id=row["id"],
                    position=j,
                    definition=contract,
                    digest=fingerprint(contract),
                )
        self.scope.record(self.db, "suite.revise", revision["id"])
        return revision
