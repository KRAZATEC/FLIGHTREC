"""Pinned comparisons over retained, project-scoped evidence."""

import json
from datetime import datetime
from typing import Literal
from uuid import UUID

import sqlalchemy as sa
from pydantic import Field, StrictInt

from flightrec.db import v1 as t
from flightrec.db import v2 as v
from flightrec.db.access import Denied
from flightrec.db.repository import Store
from flightrec.domain import Decision, Suite
from flightrec.runner import Compatibility, Input, Progress
from flightrec.runner.baselines import classify
from flightrec.runner.service import ACTIVE
from flightrec.statistics import signals
from flightrec.statistics.kernels import DRAWS, SEED, Signal, Value, holm, measure


class Policy(Input):
    version: Literal["strict-v1"] = "strict-v1"
    minimum: StrictInt = Field(default=30, ge=30, le=120)
    coverage: StrictInt = Field(default=80, ge=80, le=100)


class Request(Input):
    baseline_id: UUID
    candidate_id: UUID
    discovery_id: UUID | None = None
    graph_id: UUID | None = None
    policy: Policy = Field(default_factory=Policy)


class ProbeData(Input):
    planned: int
    eligible: int = 0
    exclusions: dict[str, int] = Field(default_factory=dict)
    failures: dict[str, int] = Field(default_factory=dict)
    critical: list[str] = Field(default_factory=list)
    sample_ids: list[UUID] = Field(default_factory=list)
    values: dict[str, list[Value]] = Field(default_factory=dict)


class Window(Input):
    run: UUID
    state: str
    start: datetime | None
    end: datetime | None
    probes: dict[str, ProbeData]
    controls: str
    endpoint: UUID
    suite: UUID
    contracts: dict[str, UUID]
    charges: int
    calls: int
    unknown: int


class Result(Input):
    family: list[Signal]
    decision: Decision
    harmful: list[str]
    confirmed: list[str]
    issues: list[str]
    seed: int = SEED
    draws: int = DRAWS
    correction: str = "Holm"
    alpha: float = 0.05
    analysis: str = "kernel-v1"
    extractor: str = "features-v1"


class Report(Input):
    id: UUID
    created_at: datetime
    request: Request
    compatibility: Compatibility
    baseline: Window
    candidate: Window
    look: int
    previous: list[str]
    result: Result


def window(s: Store, item: UUID) -> Window:
    run = s.get(v.runs, item)
    plan = s.get(v.plans, run["plan_id"])
    spec = plan["payload"]
    suite = Suite.model_validate_json(
        json.dumps(s.get(t.suite_revisions, plan["suite_revision_id"])["definition"])
    )
    if (
        spec["controls"]["extractor"] != "features-v1"
        or spec["controls"]["analysis"] != suite.kernel
    ):
        raise Denied(409)
    prog = Progress.model_validate(run["payload"])
    probes: dict[str, ProbeData] = {}
    links = {}
    names = {}
    for i, p in enumerate(suite.probes):
        names[UUID(spec["probes"][i])] = p.name
        probes[p.name] = ProbeData(
            planned=suite.repetitions, values={k: [] for k in signals(p)}
        )
        for j, c in enumerate(p.contracts):
            links[f"{p.name}/contract/{j}/{c.kind}"] = UUID(spec["contracts"][i][j])
    o, f, cres = v.observations, v.features, v.contracts
    where = (o.c.project_id == s.scope.project, o.c.run_id == item)
    rows = s.db.execute(
        sa.select(o.c.id, o.c.probe_revision_id, o.c.payload, f.c.payload.label("features"))
        .join(f, f.c.observation_id == o.c.id)
        .where(*where, f.c.extractor_revision == "features-v1")
        .order_by(o.c.sample_index, o.c.id)
    )
    for row in rows:
        probe = probes[names[row.probe_revision_id]]
        probe.sample_ids.append(row.id)
        if row.payload["eligible"]:
            probe.eligible += 1
        else:
            reason = row.payload["finish"] or row.payload["status"]
            probe.exclusions[reason] = probe.exclusions.get(reason, 0) + 1
        seen = set()
        for field in row.features["signals"]:
            k = field["key"]
            if k in probe.values and k not in seen and field["value"] is not None:
                probe.values[k].append(field["value"])
                seen.add(k)
    reverse = {u: k for k, u in links.items()}
    for entry in s.db.execute(
        sa.select(cres)
        .join(o, o.c.id == cres.c.observation_id)
        .where(*where, cres.c.verdict == "fail")
    ).mappings():
        key = reverse[entry["contract_revision_id"]]
        probe = probes[key.split("/")[0]]
        probe.failures[key] = probe.failures.get(key, 0) + 1
        if (
            entry["payload"]["critical"]
            and (
                not key.endswith("/required")
                or entry["payload"]["reason"].startswith("required/")
            )
            and key not in probe.critical
        ):
            probe.critical.append(key)
    for probe in probes.values():
        if len(probe.sample_ids) < probe.planned:
            probe.exclusions["unrecorded"] = probe.planned - len(probe.sample_ids)
    return Window(
        run=item,
        state=run["state"],
        start=prog.started_at,
        end=prog.ended_at,
        probes=probes,
        controls=spec["digest"],
        endpoint=UUID(spec["endpoint"]),
        suite=plan["suite_revision_id"],
        contracts=links,
        charges=prog.charged,
        calls=prog.calls,
        unknown=prog.unknown_attempts,
    )


def evaluate(
    a: Window, b: Window, compat: Compatibility, policy: Policy, look: int, previous: list[str]
) -> Result:
    issues = list(compat.reasons)
    sizes = {p.planned for w in (a, b) for p in w.probes.values()}
    expanded = sizes == {600}
    if 600 in sizes and not expanded:
        issues.append("sampling_changed")
    if a.state != "completed" or b.state != "completed":
        issues.append("execution/" + b.state)
    if not a.end or not b.start or a.end >= b.start:
        issues.append("window_order")
    if look > 4:
        issues.append("look_limit")
    hard = sorted(k for p in b.probes.values() for k in p.critical)
    family = []
    for name, y in sorted(b.probes.items()):
        x = a.probes.get(name)
        if not x:
            issues.append(name + "/absent")
            continue
        for key, right in sorted(y.values.items()):
            left = x.values.get(key, [])
            missing = any(
                n < policy.minimum or n * 100 < p.planned * policy.coverage
                for p, n in ((x, len(left)), (y, len(right)))
            )
            reason = (
                "incompatible"
                if compat.kind == "incompatible"
                else "insufficient_data"
                if missing
                else ""
            )
            if missing and key.startswith("contract/"):
                issues.append(name + "/" + key + "/coverage")
            if missing and key in ("label", "tool"):
                reason = "omitted"
            family.append(measure(name + "/" + key, left, right, reason, sensitive=expanded))
    corrected = iter(holm([f.p for f in family if f.p is not None]))
    family = [
        f.model_copy(update={"adjusted": next(corrected)}) if f.p is not None else f
        for f in family
    ]
    harmful = (
        sorted(
            f.key
            for f in family
            if f.flagged and "/contract/" in f.key and f.direction == "down"
        )
        if not issues
        else []
    )
    confirmed = sorted(set(harmful) & set(previous))
    warnings = sorted(
        ("operational/" if f.key.endswith(("/timeout", "/latency")) else "behavioural/") + f.key
        for f in family
        if f.flagged and "/contract/" not in f.key
    )
    if hard:
        decision = Decision(
            outcome="block",
            hard=tuple(hard),
            reasons=tuple(["critical/" + k for k in hard] + issues),
        )
    elif issues:
        decision = Decision(outcome="inconclusive", reasons=tuple(issues))
    elif confirmed or (harmful and compat.kind == "planned_release"):
        decision = Decision(
            outcome="block",
            reasons=tuple(
                ("confirmed/" if confirmed else "harmful/") + k for k in (confirmed or harmful)
            ),
        )
    elif harmful or warnings:
        decision = Decision(
            outcome="warn", reasons=tuple(["suspected/" + k for k in harmful] + warnings)
        )
    else:
        decision = Decision(outcome="pass", reasons=("complete",))
    return Result(
        analysis="sensitivity-v2" if expanded else "kernel-v1",
        family=family,
        decision=decision,
        harmful=harmful,
        confirmed=confirmed,
        issues=issues,
    )


def report(row: sa.RowMapping) -> Report:
    return Report.model_validate_json(
        json.dumps(
            dict(row["payload"], id=str(row["id"]), created_at=row["created_at"].isoformat())
        )
    )


def compare(s: Store, q: Request) -> Report:
    s.scope.require("admin", "editor")
    base = s.get(v.baselines, q.baseline_id)
    current = s.get(v.runs, q.candidate_id)
    if current["state"] in ACTIVE or current["kind"] == "baseline":
        raise Denied(409)
    prior = s.page(v.comparisons, 1, 0, baseline_id=q.baseline_id, candidate_id=q.candidate_id)
    if prior:
        existing = report(prior[0])
        if existing.request != q:
            raise Denied(409)
        return existing
    from flightrec.operations import withdrawn

    if withdrawn(s, base["run_id"]) or withdrawn(s, q.candidate_id):
        raise Denied(409)
    a = window(s, base["run_id"])
    b = window(s, q.candidate_id)
    compat = classify(s, q.baseline_id, q.candidate_id)
    previous: list[str] = []
    look = 0
    if current["kind"] != "release":
        table = v.comparisons
        history = (
            s.db.execute(
                sa.select(table)
                .where(
                    table.c.project_id == s.scope.project,
                    table.c.baseline_id == q.baseline_id,
                    table.c.payload["look"].as_integer() > 0,
                )
                .order_by(table.c.created_at.desc())
                .limit(4)
            )
            .mappings()
            .all()
        )
        look = len(history) + 1
        if current["kind"] == "confirm":
            if not history or q.discovery_id != history[0]["id"]:
                raise Denied(409)
            discovery = report(history[0])
            if (
                withdrawn(s, discovery.candidate.run)
                or discovery.request.discovery_id
                or discovery.request.policy != q.policy
                or discovery.request.graph_id != q.graph_id
                or not discovery.candidate.end
                or not b.start
                or b.start <= discovery.candidate.end
                or discovery.candidate.controls != b.controls
            ):
                raise Denied(409)
            previous = discovery.result.harmful
    if q.discovery_id and current["kind"] != "confirm":
        raise Denied(409)
    result = evaluate(a, b, compat, q.policy, look, previous)
    body = dict(
        request=q.model_dump(mode="json"),
        baseline=a.model_dump(mode="json"),
        candidate=b.model_dump(mode="json"),
        compatibility=compat.model_dump(mode="json"),
        look=look,
        previous=previous,
        result=result.model_dump(mode="json"),
    )
    row = s.add(
        v.comparisons,
        baseline_id=q.baseline_id,
        candidate_id=q.candidate_id,
        outcome=result.decision.outcome,
        payload=body,
    )
    s.scope.record(s.db, "comparison.create", row["id"])
    from flightrec.incidents import capture

    saved = report(row)
    capture(s, saved)
    return saved
