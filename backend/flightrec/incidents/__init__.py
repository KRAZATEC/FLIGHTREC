"""Typed acyclic dependency paths. Only contract failures propagate."""

from typing import Literal
from uuid import UUID

import sqlalchemy as sa
from pydantic import Field

from flightrec.analysis import Report, report
from flightrec.db import v1 as t
from flightrec.db import v2 as v
from flightrec.db import v4 as d
from flightrec.db.access import Denied
from flightrec.db.repository import Body, Store, fingerprint
from flightrec.evidence import append, pack
from flightrec.runner import Input


class Link(Input):
    contract_id: UUID
    component: str = Field(pattern="^[A-Za-z][A-Za-z0-9 -]{0,63}$")
    workflow: str = Field(pattern="^[A-Za-z][A-Za-z0-9 -]{0,63}$")


class Graph(Input):
    endpoint_id: UUID
    suite_revision_id: UUID
    links: list[Link] = Field(min_length=1, max_length=256)


class Action(Input):
    action: Literal["acknowledge", "resolve", "dismiss"]
    reason: str = Field(pattern="^[a-zA-Z0-9][a-zA-Z0-9 ._-]{2,119}$")


def create(s: Store, g: Graph) -> UUID:
    s.scope.require("admin", "editor")
    s.get(t.endpoints, g.endpoint_id)
    s.get(t.suite_revisions, g.suite_revision_id)
    valid = set(
        s.db.scalars(
            sa.select(t.contract_revisions.c.id)
            .join(
                t.probe_revisions,
                t.contract_revisions.c.probe_revision_id == t.probe_revisions.c.id,
            )
            .where(
                t.probe_revisions.c.project_id == s.scope.project,
                t.probe_revisions.c.suite_revision_id == g.suite_revision_id,
            )
        )
    )
    if any(x.contract_id not in valid for x in g.links):
        raise Denied()
    body = g.model_dump(mode="json")
    key: UUID = s.add(
        d.graphs, endpoint_id=g.endpoint_id, suite_revision_id=g.suite_revision_id, payload=body
    )["id"]
    s.scope.record(s.db, "graph.create", key)
    append(s, "graph", key, body)
    return key


def impact(r: Report, g: Graph | None) -> Body:
    b = r.candidate
    affected = set(r.result.decision.hard) | set(r.result.harmful)
    links = g.links if g else []
    paths = set()
    unknown = set()
    for k, c in b.contracts.items():
        mapped = [x for x in links if x.contract_id == c]
        if not mapped:
            unknown.add(k)
        if k in affected:
            for x in mapped:
                paths.add((str(b.endpoint), k.split("/")[0], k, x.component, x.workflow))
    return dict(
        paths=[list(p) for p in sorted(paths)],
        unmapped=sorted(unknown),
        workflows=sorted({p[-1] for p in paths}),
        incomplete=bool(r.result.issues),
    )


def capture(s: Store, r: Report) -> None:
    graph = None
    if r.request.graph_id:
        graph = Graph.model_validate(
            s.get(
                d.graphs,
                r.request.graph_id,
                endpoint_id=r.candidate.endpoint,
                suite_revision_id=r.candidate.suite,
            )["payload"]
        )
    append(s, "comparison", r.id, r.model_dump(mode="json"))
    result = r.result
    if result.decision.outcome == "pass":
        return
    category = (
        "contract"
        if result.harmful or result.decision.hard
        else "execution"
        if result.issues
        else "operational"
        if any(k.startswith("operational/") for k in result.decision.reasons)
        else "behavioural"
    )
    state = (
        "release"
        if r.compatibility.kind == "planned_release"
        else "confirmed"
        if result.confirmed
        else "critical"
        if result.decision.hard
        else "suspected"
    )
    key = fingerprint(
        dict(
            base=str(r.request.baseline_id),
            endpoint=str(r.candidate.endpoint),
            graph=str(r.request.graph_id),
            category=category,
            release=state == "release",
            signals=sorted(set(result.harmful) | set(result.decision.hard))
            or sorted(result.decision.reasons),
        )
    )
    prior = (
        s.db.execute(
            sa.select(d.cases).where(
                d.cases.c.project_id == s.scope.project,
                d.cases.c.key == key,
                d.cases.c.state.not_in(("resolved", "dismissed")),
            )
        )
        .mappings()
        .first()
    )
    body = dict(
        category=category,
        impact=impact(r, graph),
        graph_id=str(r.request.graph_id) if graph else None,
        decision=result.decision.outcome,
    )
    if prior:
        item = prior["id"]
        if state == "suspected":
            state = prior["state"]
        s.db.execute(
            d.cases.update()
            .where(d.cases.c.project_id == s.scope.project, d.cases.c.id == item)
            .values(comparison_id=r.id, state=state, payload=body)
        )
    else:
        item = s.add(d.cases, key=key, state=state, comparison_id=r.id, payload=body)["id"]
    event(s, item, r.id, state, "comparison", body)


def event(s: Store, item: UUID, comparison: UUID, state: str, reason: str, body: Body) -> None:
    data = dict(state=state, reason=reason, comparison=str(comparison), snapshot=body)
    s.add(d.transitions, incident_id=item, comparison_id=comparison, payload=data)
    s.scope.record(s.db, "incident." + state, item)
    append(s, "incident", item, data)


def change(s: Store, item: UUID, action: Action) -> None:
    s.scope.require("admin", "editor")
    row = s.get(d.cases, item)
    if row["state"] in ("resolved", "dismissed") or (
        row["state"] == "acknowledged" and action.action == "acknowledge"
    ):
        raise Denied(409)
    state = {"resolve": "resolved", "dismiss": "dismissed", "acknowledge": "acknowledged"}[
        action.action
    ]
    s.db.execute(
        d.cases.update()
        .where(d.cases.c.project_id == s.scope.project, d.cases.c.id == item)
        .values(state=state)
    )
    event(s, item, row["comparison_id"], state, action.reason, row["payload"])


def summary(row: sa.RowMapping) -> Body:
    return dict(
        row["payload"],
        id=str(row["id"]),
        state=row["state"],
        comparison_id=str(row["comparison_id"]),
        created_at=row["created_at"].isoformat(),
    )


def detail(s: Store, item: UUID) -> Body:
    case = summary(s.get(d.cases, item))
    case["timeline"] = [
        dict(x["payload"], at=x["created_at"].isoformat(), actor=str(x["actor_id"]))
        for x in s.page(d.transitions, 100, 0, incident_id=item)
    ]
    return case


def export(s: Store, item: UUID) -> bytes:
    s.scope.require("admin", "editor")
    case = detail(s, item)
    r = report(s.get(v.comparisons, UUID(case["comparison_id"])))
    from flightrec.operations import withdrawn

    expired = any(withdrawn(s, w.run) for w in (r.baseline, r.candidate))
    samples: list[Body] = []
    definitions = []
    for w in (r.baseline, r.candidate):
        plan = s.get(v.plans, s.get(v.runs, w.run)["plan_id"])
        spec = plan["payload"]
        definitions.append(
            dict(
                id=str(w.run),
                controls=spec["controls"],
                stream=spec.get("stream"),
                request={k: v for k, v in spec["request"].items() if k != "idempotency_key"},
                settings={
                    k: v
                    for k, v in spec["settings"].items()
                    if k not in ("credential_id", "origin")
                },
            )
        )
        if not expired:
            samples.extend(
                dict(x["payload"], run=str(w.run))
                for x in s.page(v.observations, 1800, 0, run_id=w.run)
            )
    graph = s.get(d.graphs, r.request.graph_id)["payload"] if r.request.graph_id else None
    import platform
    from importlib.metadata import version

    body = dict(
        case,
        environment=dict(
            python=platform.python_version(),
            numpy=version("numpy"),
            flightrec=version("flightrec"),
        ),
        project=str(s.scope.project),
        incident=str(item),
        graph=graph,
        report=None if expired else r.model_dump(mode="json"),
        samples=samples,
        definitions=definitions,
        omissions=["raw", "credentials", "tool names", "labels"]
        + (["expired"] if expired else []),
    )
    append(s, "export", item, body)
    s.scope.record(s.db, "incident.export", item)
    return pack(s, body)
