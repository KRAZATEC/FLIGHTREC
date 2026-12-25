"""Versioned control resources. Every project access passes through scoped()."""

from collections.abc import Iterator
from typing import Annotated
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from flightrec import analysis, incidents
from flightrec import operations as ops
from flightrec import runner as r
from flightrec.api import models as m
from flightrec.db import access, v2
from flightrec.db import v1 as t
from flightrec.db import v4 as d
from flightrec.db.repository import Body, Kind, Store, create_project, list_projects
from flightrec.runner import baselines, service

router = APIRouter(
    prefix="/api/v1",
    responses={
        i: {"model": m.Error} for i in (400, 401, 403, 404, 409, 413, 415, 422, 500, 503)
    },
)
projects = APIRouter(prefix="/projects")
bearer = HTTPBearer(auto_error=False)


def transaction(request: Request) -> Iterator[sa.Connection]:
    with request.app.state.engine.begin() as conn:
        yield conn


DB = Annotated[sa.Connection, Depends(transaction, scope="function")]


def identity(
    request: Request,
    db: DB,
    auth: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> access.Identity:
    return access.authenticate(db, request.app.state.profile, auth.credentials if auth else "")


User = Annotated[access.Identity, Depends(identity)]


def scoped(request: Request, project_id: UUID, db: DB, user: User) -> Store:
    return Store(db, access.authorize(db, user, project_id, write=request.method != "GET"))


Project = Annotated[Store, Depends(scoped)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=100000)]
P = "/{project_id}"


@router.get("/auth/me")
def me(user: User) -> m.Who:
    return m.Who(
        principal_id=user.principal, project_id=user.project, expires_at=user.expires_at
    )


@projects.post("", status_code=201)
def new_project(data: m.Name, db: DB, user: User) -> m.Named:
    return m.Named.model_validate(create_project(db, user, data.name))


@projects.get("")
def visible(db: DB, user: User, limit: Limit = 25, offset: Offset = 0) -> list[m.Named]:
    return [m.Named.model_validate(row) for row in list_projects(db, user, limit, offset)]


@projects.get(P)
def read_project(store: Project) -> m.Named:
    return m.Named.model_validate(store.project())


@projects.patch(P)
def rename(store: Project, data: m.Name) -> m.Named:
    return m.Named.model_validate(store.edit(data.name))


@projects.delete(P, status_code=204)
def archive(store: Project) -> Response:
    store.edit(None)
    return Response(status_code=204)


@projects.post(P + "/tokens", status_code=201)
def issue_token(store: Project, user: User, data: m.Grant) -> m.Issued:
    token_id, value, expires = access.grant(
        store.db, user, store.scope, data.role, data.ttl_seconds
    )
    return m.Issued(id=token_id, token=value, role=data.role, expires_at=expires)


@projects.get(P + "/tokens")
def tokens(store: Project, limit: Limit = 25, offset: Offset = 0) -> list[m.Token]:
    store.scope.require("admin")
    return [m.Token.model_validate(row) for row in store.page(t.tokens, limit, offset)]


@projects.delete(P + "/tokens/{token_id}", status_code=204)
def revoke_token(store: Project, token_id: UUID) -> Response:
    access.revoke(store.db, store.scope, token_id)
    return Response(status_code=204)


@projects.post(P + "/credentials", status_code=201)
def allocate(store: Project, data: m.Input) -> m.Reference:
    return m.Reference.model_validate(store.credential())


@projects.get(P + "/credentials")
def references(store: Project, limit: Limit = 25, offset: Offset = 0) -> list[m.Reference]:
    store.scope.require("admin")
    return [m.Reference.model_validate(row) for row in store.page(t.credentials, limit, offset)]


@projects.post(P + "/credentials/{item}/rotate")
def rotate(store: Project, item: UUID, data: m.Input) -> m.Reference:
    return m.Reference.model_validate(store.credential(item))


@projects.delete(P + "/credentials/{item}", status_code=204)
def disable(store: Project, item: UUID) -> Response:
    store.credential(item, revoke=True)
    return Response(status_code=204)


def revision(row: sa.RowMapping) -> m.Revision:
    spec = row["definition"]
    summary: m.EndpointSummary | m.SuiteSummary
    if "endpoint_id" in row:
        summary = m.EndpointSummary.model_validate(spec)
    else:
        summary = m.SuiteSummary(
            probes=[p["name"] for p in spec["probes"]],
            repetitions=spec["repetitions"],
            contract_count=sum(len(p["contracts"]) for p in spec["probes"]),
        )
    return m.Revision.model_validate(
        dict(row, summary=summary, resource_id=row.get("endpoint_id") or row.get("suite_id"))
    )


@projects.post(P + "/endpoints", status_code=201)
def register(store: Project, data: m.NewEndpoint) -> m.Revision:
    config = data.definition
    return revision(
        store.endpoint(config.model_dump(mode="json"), config.credential_id, name=data.name)
    )


@projects.post(P + "/endpoints/{item}/revisions", status_code=201)
def revise_endpoint(store: Project, item: UUID, data: m.Endpoint) -> m.Revision:
    return revision(store.endpoint(data.model_dump(mode="json"), data.credential_id, item=item))


@projects.post(P + "/suites", status_code=201)
def import_suite(store: Project, data: m.NewSuite) -> m.Revision:
    store.scope.require("admin", "editor")
    return revision(store.suite(data.definition.validated(), name=data.name))


@projects.post(P + "/suites/{item}/revisions", status_code=201)
def revise_suite(store: Project, item: UUID, data: m.SuiteInput) -> m.Revision:
    store.scope.require("admin", "editor")
    return revision(store.suite(data.validated(), item=item))


def read_routes(kind: Kind, parent: sa.Table, child: sa.Table, field: str) -> None:
    path = P + "/" + kind

    @projects.get(path, name="list_" + kind)
    def page(store: Project, limit: Limit = 25, offset: Offset = 0) -> list[m.Named]:
        return [m.Named.model_validate(row) for row in store.page(parent, limit, offset)]

    @projects.get(path + "/{item}", name="get_" + kind)
    def one(store: Project, item: UUID) -> m.Named:
        return m.Named.model_validate(store.get(parent, item))

    @projects.get(path + "/{item}/revisions", name=kind + "_history")
    def history(
        store: Project, item: UUID, limit: Limit = 25, offset: Offset = 0
    ) -> list[m.Revision]:
        store.get(parent, item)
        return [revision(row) for row in store.page(child, limit, offset, **{field: item})]

    @projects.get(path + "/{item}/revisions/{revision_id}", name=kind + "_revision")
    def snapshot(store: Project, item: UUID, revision_id: UUID) -> m.Revision:
        return revision(store.get(child, revision_id, **{field: item}))


read_routes("endpoints", t.endpoints, t.endpoint_revisions, "endpoint_id")
read_routes("suites", t.suites, t.suite_revisions, "suite_id")


@projects.get(P + "/suites/{item}/revisions/{revision_id}/estimate")
def estimate(store: Project, item: UUID, revision_id: UUID) -> r.Estimate:
    import json

    from flightrec.domain import Suite

    row = store.get(t.suite_revisions, revision_id, suite_id=item)
    return service.estimate(Suite.model_validate_json(json.dumps(row["definition"])))


@projects.post(P + "/runs", status_code=202)
def enqueue(store: Project, user: User, data: r.Start, request: Request) -> r.Status:
    return service.enqueue(store, user, data, request.app.state.chat_binding)


@projects.get(P + "/runs/{item}")
def run_status(store: Project, item: UUID) -> r.Status:
    return service.status(store, item)


@projects.post(P + "/runs/{item}/cancel")
def cancel(store: Project, item: UUID, data: m.Input) -> r.Status:
    return service.cancel(store, item)


@projects.get(P + "/runs/{item}/samples")
def samples(
    store: Project, item: UUID, limit: Limit = 25, offset: Offset = 0
) -> list[r.Sample]:
    store.get(v2.runs, item)
    if ops.withdrawn(store, item):
        raise access.Denied()
    return [
        r.Sample.model_validate(s["payload"])
        for s in store.page(v2.observations, limit, offset, run_id=item)
    ]


@projects.post(P + "/baselines", status_code=201)
def draft(store: Project, data: r.Draft) -> r.Baseline:
    return baselines.create(store, data)


@projects.get(P + "/baselines")
def snapshots(store: Project, limit: Limit = 25, offset: Offset = 0) -> list[r.Baseline]:
    return [baselines.view(b) for b in store.page(v2.baselines, limit, offset)]


@projects.get(P + "/baselines/{item}")
def baseline(store: Project, item: UUID) -> r.Baseline:
    return baselines.view(store.get(v2.baselines, item))


@projects.post(P + "/baselines/{item}/approve")
def approve(store: Project, item: UUID, data: m.Input) -> r.Baseline:
    return baselines.transition(store, item, True)


@projects.post(P + "/baselines/{item}/revoke")
def revoke_baseline(store: Project, item: UUID, data: m.Input) -> r.Baseline:
    return baselines.transition(store, item, False)


@projects.get(P + "/baselines/{item}/compatibility/{candidate}")
def compatibility(store: Project, item: UUID, candidate: UUID) -> r.Compatibility:
    return baselines.classify(store, item, candidate)


@projects.get(P + "/runs")
def list_runs(store: Project, limit: Limit = 25, offset: Offset = 0) -> list[r.Status]:
    return [service.status(store, row["id"]) for row in store.page(v2.runs, limit, offset)]


@projects.post(P + "/comparisons", status_code=201)
def compare_runs(store: Project, data: analysis.Request) -> analysis.Report:
    return ops.project_report(store, analysis.compare(store, data))


@projects.get(P + "/comparisons/{item}")
def comparison(store: Project, item: UUID) -> analysis.Report:
    return ops.project_report(store, analysis.report(store.get(v2.comparisons, item)))


@projects.get(P + "/comparisons")
def reports(store: Project, limit: Limit = 10, offset: Offset = 0) -> list[dict[str, object]]:
    return [
        dict(
            id=row["id"],
            created_at=row["created_at"],
            outcome=row["outcome"],
            candidate_id=row["candidate_id"],
            baseline_id=row["baseline_id"],
        )
        for row in store.page(v2.comparisons, limit, offset)
    ]


class MappingInput(m.Input):
    endpoint_id: UUID
    suite_revision_id: UUID


@projects.post(P + "/graphs/demo", status_code=201)
def example_graph(store: Project, data: MappingInput) -> dict[str, UUID]:
    store.get(t.suite_revisions, data.suite_revision_id)
    links = []
    for probe in store.page(
        t.probe_revisions, 100, 0, suite_revision_id=data.suite_revision_id
    ):
        name = probe["definition"]["name"]
        workflow = {
            "invoice": "Invoice processing",
            "classifier": "Order triage",
            "support": "Support routing",
        }[name.partition("-")[0]]
        for contract in store.page(t.contract_revisions, 16, 0, probe_revision_id=probe["id"]):
            links.append(
                incidents.Link(
                    contract_id=contract["id"], component=name + " adapter", workflow=workflow
                )
            )
    return {"id": incidents.create(store, incidents.Graph(**data.model_dump(), links=links))}


@projects.post(P + "/graphs", status_code=201)
def create_graph(store: Project, data: incidents.Graph) -> dict[str, UUID]:
    return {"id": incidents.create(store, data)}


@projects.get(P + "/graphs")
def graphs(store: Project, limit: Limit = 25, offset: Offset = 0) -> list[Body]:
    return [dict(x["payload"], id=x["id"]) for x in store.page(d.graphs, limit, offset)]


@projects.get(P + "/incidents")
def cases(store: Project, limit: Limit = 25, offset: Offset = 0) -> list[Body]:
    return [incidents.summary(x) for x in store.page(d.cases, limit, offset)]


@projects.get(P + "/incidents/{item}")
def incident(store: Project, item: UUID) -> Body:
    return incidents.detail(store, item)


@projects.post(P + "/incidents/{item}/events")
def transition(store: Project, item: UUID, data: incidents.Action) -> Body:
    incidents.change(store, item, data)
    return incidents.detail(store, item)


@projects.post(P + "/incidents/{item}/export", response_class=Response)
def bundle(store: Project, item: UUID, data: m.Input) -> Response:
    return Response(incidents.export(store, item), media_type="application/zip")


@projects.get(P + "/ledger/head")
def head(store: Project) -> Body:
    rows = store.db.execute(
        sa.select(d.ledger.c.seq, d.ledger.c.digest)
        .where(d.ledger.c.project_id == store.scope.project)
        .order_by(d.ledger.c.seq.desc())
        .limit(1)
    ).first()
    return dict(sequence=rows.seq, head=rows.digest) if rows else dict(sequence=0, head=None)


@projects.get(P + "/audit")
def audit_events(store: Project, limit: Limit = 25, offset: Offset = 0) -> list[Body]:
    store.scope.require("admin")
    return [dict(row) for row in store.page(t.audit, limit, offset)]


@projects.get(P + "/metrics")
def metrics(store: Project, request: Request) -> Body:
    return dict(ops.metrics(store), profile=request.app.state.profile, role=store.scope.role)


@projects.post(P + "/schedules", status_code=201)
def schedule(store: Project, user: User, data: ops.Schedule) -> dict[str, UUID]:
    return dict(id=ops.schedule(store, user, data))


@projects.get(P + "/schedules")
def schedules(store: Project, limit: Limit = 25, offset: Offset = 0) -> list[Body]:
    return [
        dict(
            x["payload"]["settings"],
            id=x["id"],
            enabled=x["enabled"],
            last=[
                dict(y["payload"], slot=y["slot"], run_id=y["run_id"])
                for y in store.page(d.slots, 1, 0, schedule_id=x["id"])
            ],
        )
        for x in store.page(d.schedules, limit, offset)
    ]


@projects.delete(P + "/schedules/{item}", status_code=204)
def disable_schedule(store: Project, item: UUID) -> Response:
    ops.disable(store, item)
    return Response(status_code=204)


@projects.delete(P + "/runs/{item}/samples", status_code=204)
def expire(store: Project, item: UUID) -> Response:
    ops.expire(store, item)
    return Response(status_code=204)


@projects.post(P + "/retention/sweep")
def sweep(store: Project) -> dict[str, int]:
    return dict(processed=ops.sweep(store))


@projects.post(P + "/gate")
def gate(store: Project, data: analysis.Request) -> Body:
    saved = analysis.compare(store, data)
    current = baselines.classify(store, data.baseline_id, data.candidate_id)
    decision = saved.result.decision.model_dump(mode="json")
    if any(ops.withdrawn(store, w.run) for w in (saved.baseline, saved.candidate)):
        current.reasons.append("payload_expired")
    if current.reasons and not saved.result.decision.hard:
        decision = dict(outcome="inconclusive", reasons=current.reasons)
    return dict(
        schema_version=1,
        comparison=saved.id,
        decision=decision,
        coverage={k: v.eligible for k, v in saved.candidate.probes.items()},
    )


router.include_router(projects)
