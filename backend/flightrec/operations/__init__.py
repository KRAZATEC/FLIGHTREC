"""UTC interval scheduler and bounded operations. Simulator only."""

from datetime import timedelta
from uuid import UUID

import sqlalchemy as sa
from pydantic import AwareDatetime, Field, StrictInt

from flightrec.analysis import Report
from flightrec.db import v1 as t
from flightrec.db import v2 as v
from flightrec.db import v4 as d
from flightrec.db.access import Denied, Identity, authorize
from flightrec.db.repository import Body, Store
from flightrec.evidence import append
from flightrec.runner import Input, Start
from flightrec.runner.service import ACTIVE, clock, enqueue


class Schedule(Input):
    baseline_id: UUID
    minutes: StrictInt = Field(ge=5, le=10080)
    expires_at: AwareDatetime
    call_cap: StrictInt = Field(ge=1, le=5400)
    token_cap: StrictInt = Field(ge=1, le=10000000)


def schedule(s: Store, user: Identity, data: Schedule) -> UUID:
    s.scope.require("admin")
    b = s.get(v.baselines, data.baseline_id)
    plan = s.get(v.plans, s.get(v.runs, b["run_id"])["plan_id"])
    spec = plan["payload"]
    total = sum(x["successful"] for x in b["payload"]["counts"].values())
    if (
        b["state"] != "approved"
        or spec["settings"]["adapter"] != "simulator-v1"
        or not clock(s.db) < data.expires_at <= min(b["expires_at"], user.expires_at)
        or data.call_cap < total
        or data.token_cap < total * spec["bound"]
    ):
        raise Denied(409)
    key: UUID = s.add(
        d.schedules,
        baseline_id=data.baseline_id,
        expires_at=data.expires_at,
        enabled=True,
        payload=dict(
            settings=data.model_dump(mode="json"),
            grant=str(user.token_id),
            profile=user.profile,
        ),
    )["id"]
    s.scope.record(s.db, "schedule.create", key)
    return key


def disable(s: Store, item: UUID) -> None:
    s.scope.require("admin")
    s.get(d.schedules, item)
    s.db.execute(
        d.schedules.update()
        .where(d.schedules.c.project_id == s.scope.project, d.schedules.c.id == item)
        .values(enabled=False)
    )
    s.scope.record(s.db, "schedule.disable", item)


def tick(engine: sa.Engine, profile: str) -> int:
    created = 0
    with engine.connect() as db:
        ids = list(
            db.scalars(
                sa.select(d.schedules.c.id).where(
                    d.schedules.c.enabled,
                    d.schedules.c.expires_at > sa.func.clock_timestamp(),
                    d.schedules.c.payload["profile"].astext == profile,
                )
            )
        )
    for key in ids:
        with engine.begin() as db:
            project = db.scalar(
                sa.select(d.schedules.c.project_id).where(d.schedules.c.id == key)
            )
            if not db.scalar(
                sa.select(t.projects.c.id)
                .where(t.projects.c.id == project)
                .with_for_update(skip_locked=True)
            ):
                continue
            row = (
                db.execute(
                    sa.select(d.schedules)
                    .where(d.schedules.c.id == key, d.schedules.c.enabled)
                    .with_for_update(skip_locked=True)
                )
                .mappings()
                .first()
            )
            if not row:
                continue
            now = clock(db)
            tok = (
                db.execute(
                    sa.select(t.tokens)
                    .join(t.principals, t.principals.c.id == t.tokens.c.principal_id)
                    .where(
                        t.tokens.c.id == UUID(row["payload"]["grant"]),
                        t.tokens.c.principal_id == row["actor_id"],
                        t.tokens.c.revoked_at.is_(None),
                        t.tokens.c.expires_at > now,
                        t.principals.c.active,
                        t.tokens.c.profile == profile,
                    )
                )
                .mappings()
                .first()
            )
            if not tok or row["expires_at"] <= now:
                continue
            user = Identity(
                row["actor_id"], tok["project_id"], tok["id"], tok["expires_at"], tok["profile"]
            )
            try:
                s = Store(db, authorize(db, user, row["project_id"], write=True))
                s.scope.require("admin")
            except Denied:
                continue
            data = Schedule.model_validate(row["payload"]["settings"])
            interval = timedelta(minutes=data.minutes)
            slot = row["created_at"] + ((now - row["created_at"]) // interval) * interval
            if db.scalar(
                sa.select(d.slots.c.id).where(
                    d.slots.c.schedule_id == key, d.slots.c.slot == slot
                )
            ):
                continue
            b = s.get(v.baselines, data.baseline_id)
            plan = s.get(v.plans, s.get(v.runs, b["run_id"])["plan_id"])
            spec = plan["payload"]
            if (
                b["state"] != "approved"
                or b["expires_at"] <= now
                or spec["settings"]["adapter"] != "simulator-v1"
            ):
                disable(s, key)
                continue
            busy = db.scalar(
                sa.select(v.runs.c.id)
                .join(v.plans, v.plans.c.id == v.runs.c.plan_id)
                .where(
                    v.runs.c.project_id == s.scope.project,
                    v.plans.c.payload["endpoint"].astext == spec["endpoint"],
                    v.runs.c.state.in_(ACTIVE),
                )
                .limit(1)
            )
            run = None
            reason = "overlap"
            if not busy:
                q = Start(
                    endpoint_revision_id=plan["endpoint_revision_id"],
                    suite_revision_id=plan["suite_revision_id"],
                    kind="candidate",
                    seed=spec["request"]["seed"],
                    call_cap=data.call_cap,
                    token_cap=data.token_cap,
                    idempotency_key=f"slot-{key}-{int(slot.timestamp())}",
                )
                try:
                    run = enqueue(s, user, q, None).id
                    created += 1
                    reason = "queued"
                except Denied:
                    reason = "denied"
            s.add(d.slots, schedule_id=key, run_id=run, slot=slot, payload=dict(reason=reason))
            s.scope.record(db, "schedule." + reason, key)
    return created


def withdrawn(s: Store, item: UUID) -> bool:
    run = s.get(v.runs, item)
    return run["created_at"] + timedelta(days=30) <= clock(s.db) or bool(
        s.page(d.tombstones, 1, 0, run_id=item)
    )


def project_report(s: Store, r: Report) -> Report:
    for window in (r.baseline, r.candidate):
        if withdrawn(s, window.run):
            for probe in window.probes.values():
                probe.values.clear()
                probe.sample_ids.clear()
    return r


def expire(s: Store, item: UUID) -> None:
    s.scope.require("admin")
    if s.get(v.runs, item)["state"] in ACTIVE:
        raise Denied(409)
    if not s.page(d.tombstones, 1, 0, run_id=item):
        body = dict(reason="payload_expired", retained="immutable numeric metadata")
        s.add(d.tombstones, run_id=item, payload=body)
        s.scope.record(s.db, "retention.expire", item)
        append(s, "retention", item, body)
    purge(s, item)


def purge(s: Store, item: UUID) -> None:
    """Remove per-sample JSON and cached arrays, including legacy withdrawals."""
    from flightrec.runner.baselines import transition

    s.scope.require("admin")
    if not s.page(d.tombstones, 1, 0, run_id=item):
        raise Denied(409)
    project = s.scope.project
    for key in list(
        s.db.scalars(
            sa.select(v.baselines.c.id).where(
                v.baselines.c.project_id == project,
                v.baselines.c.run_id == item,
                v.baselines.c.state.in_(("draft", "approved")),
            )
        )
    ):
        transition(s, key, False)
    o = v.observations
    match = (o.c.project_id == project, o.c.run_id == item)
    ids = sa.select(o.c.id).where(*match)
    removed = 0
    for table in (v.contracts, v.features):
        result = s.db.execute(
            table.update()
            .where(
                table.c.project_id == project,
                table.c.observation_id.in_(ids),
                table.c.payload != {},
            )
            .values(payload={})
        )
        removed += result.rowcount
    removed += s.db.execute(
        o.update().where(*match, o.c.payload != {}).values(payload={})
    ).rowcount
    for side in ("baseline", "candidate"):
        table = v.comparisons
        # Strip the affected side only. Summary counts and verdicts stay pinned.
        new_body = sa.func.jsonb_set(
            table.c.payload,
            sa.cast([side], sa.ARRAY(sa.Text)),
            sa.func.flightrec_strip(table.c.payload[side]),
        )
        removed += s.db.execute(
            table.update()
            .where(
                table.c.project_id == project,
                table.c.payload[side]["run"].astext == str(item),
                table.c.payload != new_body,
            )
            .values(payload=new_body)
        ).rowcount
    if removed:
        s.scope.record(s.db, "retention.purge", item)
        append(s, "purge", item, dict(removed_payloads=removed))


def sweep(s: Store) -> int:
    s.scope.require("admin")
    runs = v.runs
    old = runs.c.created_at <= clock(s.db) - timedelta(days=30)
    tombstoned = sa.exists(
        sa.select(1).where(
            d.tombstones.c.project_id == runs.c.project_id, d.tombstones.c.run_id == runs.c.id
        )
    )
    pending = sa.exists(
        sa.select(1).where(
            t.audit.c.project_id == runs.c.project_id,
            t.audit.c.resource_id == runs.c.id,
            t.audit.c.action == "retention.purge",
        )
    )
    ids = list(
        s.db.scalars(
            sa.select(runs.c.id)
            .where(
                runs.c.project_id == s.scope.project,
                runs.c.state.not_in(ACTIVE),
                sa.or_(sa.and_(old, ~tombstoned), sa.and_(tombstoned, ~pending)),
            )
            .order_by(runs.c.created_at, runs.c.id)
            .limit(10)
        )
    )
    for key in ids:
        expire(s, key)
        if not s.db.scalar(
            sa.select(t.audit.c.id)
            .where(
                t.audit.c.project_id == s.scope.project,
                t.audit.c.resource_id == key,
                t.audit.c.action == "retention.purge",
            )
            .limit(1)
        ):
            s.scope.record(s.db, "retention.purge", key)
    return len(ids)


def metrics(s: Store) -> Body:
    p = s.scope.project

    def groups(table: sa.Table) -> dict[str, int]:
        return {
            k: n
            for k, n in s.db.execute(
                sa.select(table.c.state, sa.func.count())
                .where(table.c.project_id == p)
                .group_by(table.c.state)
            )
        }

    def count(table: sa.Table, *filters: sa.ColumnElement[bool]) -> int:
        return int(
            s.db.scalar(
                sa.select(sa.func.count())
                .select_from(table)
                .where(table.c.project_id == p, *filters)
            )
            or 0
        )

    oldest = s.db.scalar(
        sa.select(sa.func.min(v.runs.c.created_at)).where(
            v.runs.c.project_id == p, v.runs.c.state == "queued"
        )
    )
    times = s.db.execute(
        sa.select(
            sa.func.avg(
                sa.extract(
                    "epoch",
                    sa.cast(v.runs.c.payload["ended_at"].astext, t.timestamp)
                    - sa.cast(v.runs.c.payload["started_at"].astext, t.timestamp),
                )
            )
        ).where(v.runs.c.project_id == p)
    ).scalar()
    totals = s.db.execute(
        sa.select(
            *[
                sa.func.sum(v.runs.c.payload[k].as_integer())
                for k in (
                    "calls",
                    "charged",
                    "known_tokens",
                    "unknown_attempts",
                    "eligible",
                    "done",
                )
            ]
        ).where(v.runs.c.project_id == p)
    ).one()
    return dict(
        runs=groups(v.runs),
        incidents=groups(d.cases),
        db="ready",
        oldest_queued=oldest,
        mean_duration_seconds=float(times) if times is not None else None,
        eligible_rate=totals[4] / totals[5] if totals[5] else None,
        leases=count(v.jobs, v.jobs.c.lease_until > sa.func.clock_timestamp()),
        active_baselines=count(
            v.baselines,
            v.baselines.c.state == "approved",
            v.baselines.c.expires_at > sa.func.clock_timestamp(),
        ),
        **dict(
            zip(
                ("attempts", "charged", "known_tokens", "unknown", "eligible", "done"),
                [int(x or 0) for x in totals],
                strict=True,
            )
        ),
    )
