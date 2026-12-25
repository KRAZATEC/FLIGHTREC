"""Immutable snapshots. Project write lock serializes promotion and revocation."""

from datetime import timedelta
from uuid import UUID

import sqlalchemy as sa

from flightrec.db.access import Denied
from flightrec.db.repository import Store, fingerprint
from flightrec.db.v2 import baselines, contracts, features, observations, plans, runs
from flightrec.db.v3 import events, heads
from flightrec.runner import Baseline, Compatibility, Draft, Progress
from flightrec.runner.service import clock


def view(row: sa.RowMapping) -> Baseline:
    return Baseline(
        id=row["id"],
        state=row["state"],
        run_id=row["run_id"],
        expires_at=row["expires_at"],
        digest=row["payload"]["digest"],
        eligible=row["payload"]["eligible"],
    )


def record(store: Store, item: UUID, state: str) -> None:
    store.add(events, baseline_id=item, payload=dict(state=state))
    store.scope.record(store.db, "baseline." + state, item)


def create(store: Store, data: Draft) -> Baseline:
    store.scope.require("admin")
    from flightrec.operations import withdrawn

    if withdrawn(store, data.run_id):
        raise Denied(409)
    run = store.get(runs, data.run_id)
    plan = store.get(plans, run["plan_id"])["payload"]
    p = Progress.model_validate(run["payload"])
    expiry = run["created_at"] + timedelta(days=data.days)
    if (
        run["state"] != "completed"
        or run["kind"] != "baseline"
        or expiry <= clock(store.db)
        or p.done != p.total
        or len(p.counts) != len(plan["probes"])
        or any(
            c["eligible"] < 30 or c["eligible"] * 5 < c["successful"] * 4
            for c in p.counts.values()
        )
    ):
        raise Denied(409)
    where = (
        observations.c.project_id == store.scope.project,
        observations.c.run_id == data.run_id,
    )
    invalid = (
        sa.select(contracts.c.id)
        .join(observations, observations.c.id == contracts.c.observation_id)
        .where(
            *where,
            sa.or_(
                contracts.c.verdict == "error",
                sa.and_(
                    contracts.c.verdict == "fail", contracts.c.payload["critical"].as_boolean()
                ),
            ),
        )
        .limit(1)
    )
    if store.db.scalar(invalid):
        raise Denied(409)
    rows = store.db.execute(
        sa.select(observations.c.id, features.c.id)
        .join(features, features.c.observation_id == observations.c.id)
        .where(
            *where,
            observations.c.payload["eligible"].as_boolean(),
            features.c.extractor_revision == plan["controls"]["extractor"],
        )
        .order_by(observations.c.id)
    )
    evidence = [[str(oid), str(fid)] for oid, fid in rows]
    if len(evidence) != p.eligible:
        raise Denied(409)
    body = dict(
        run=str(data.run_id),
        plan=plan["digest"],
        evidence=evidence,
        eligible=p.eligible,
        counts=p.counts,
        expires=expiry.isoformat(),
        endpoint=plan["endpoint"],
        suite=plan["suite"],
    )
    row = store.add(
        baselines,
        run_id=data.run_id,
        state="draft",
        expires_at=expiry,
        payload=dict(body, digest=fingerprint(body)),
    )
    record(store, row["id"], "draft")
    return view(row)


def transition(store: Store, item: UUID, approve: bool) -> Baseline:
    store.scope.require("admin")
    row = store.get(baselines, item)

    def change(key: UUID, state: str) -> None:
        store.db.execute(
            baselines.update()
            .where(baselines.c.project_id == store.scope.project, baselines.c.id == key)
            .values(state=state)
        )
        record(store, key, state)

    if approve:
        if row["state"] != "draft" or row["expires_at"] <= clock(store.db):
            raise Denied(409)
        endpoint, suite = UUID(row["payload"]["endpoint"]), UUID(row["payload"]["suite"])
        old = store.page(heads, 1, 0, endpoint_id=endpoint, suite_id=suite)
        if old:
            change(old[0]["baseline_id"], "superseded")
            store.db.execute(
                heads.update()
                .where(heads.c.id == old[0]["id"], heads.c.project_id == store.scope.project)
                .values(baseline_id=item, actor_id=store.scope.actor)
            )
        else:
            store.add(heads, endpoint_id=endpoint, suite_id=suite, baseline_id=item)
        change(item, "approved")
    else:
        if row["state"] not in ("draft", "approved"):
            raise Denied(409)
        store.db.execute(
            heads.delete().where(
                heads.c.project_id == store.scope.project, heads.c.baseline_id == item
            )
        )
        change(item, "revoked")
    return view(store.get(baselines, item))


def classify(store: Store, item: UUID, candidate: UUID) -> Compatibility:
    base = store.get(baselines, item)
    run = store.get(runs, candidate)
    a = store.get(plans, store.get(runs, base["run_id"])["plan_id"])["payload"]
    b = store.get(plans, run["plan_id"])["payload"]
    reasons = []
    if base["state"] != "approved":
        reasons.append(base["state"])
    if base["expires_at"] <= clock(store.db):
        reasons.append("expired")
    if run["kind"] == "baseline":
        reasons.append("candidate_required")
    reasons.extend(
        k + "_changed" for k, v in a["controls"].items() if b["controls"].get(k) != v
    )
    diff = sorted(k for k, v in a["settings"].items() if b["settings"].get(k) != v)
    release = run["kind"] == "release"
    if diff and not release:
        reasons.append("endpoint_changed")
    return Compatibility(
        kind="incompatible" if reasons else "planned_release" if release else "same_config",
        reasons=reasons,
        differences=diff,
    )
