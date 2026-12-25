"""Short transactions on either side of I/O. Generation fences all writes."""

import json
import secrets
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID, uuid4, uuid5

import sqlalchemy as sa

from flightrec.contracts import evaluate
from flightrec.db import v1 as t
from flightrec.db.access import Denied, Scope
from flightrec.db.repository import Body, Store
from flightrec.db.v2 import contracts, features, jobs, observations, plans, runs
from flightrec.db.v3 import attempts
from flightrec.domain import Observation, Plan, Probe, Suite
from flightrec.endpoints import EndpointAdapter, Local, Reply
from flightrec.features import extract
from flightrec.runner import Progress, Sample, Start
from flightrec.runner.service import ACTIVE, Binding, clock, save, validate_binding
from flightrec.simulator import Simulator

TTL = timedelta(seconds=60)


class RunSimulator(Simulator):
    """Every pinned execution plan owns a distinct deterministic stream."""

    window: int


@dataclass(frozen=True)
class Lease:
    run: UUID
    scope: Scope
    owner: UUID
    generation: int


def claim(engine: sa.Engine, profile: str = "dev") -> Lease | None:
    with engine.begin() as db:
        db.execute(sa.text("SELECT pg_advisory_xact_lock(1875522)"))
        now = clock(db)
        source = jobs.join(runs, jobs.c.run_id == runs.c.id).join(
            plans, runs.c.plan_id == plans.c.id
        )
        endpoint = plans.c.payload["endpoint"].astext
        busy = list(
            db.scalars(
                sa.select(endpoint).select_from(source).where(jobs.c.lease_until > now).limit(4)
            )
        )
        if len(busy) >= 4:
            return None
        stmt = (
            sa.select(jobs)
            .select_from(source)
            .where(
                runs.c.state.in_(ACTIVE),
                plans.c.payload["profile"].astext == profile,
                endpoint.not_in(busy),
                sa.or_(
                    runs.c.payload["retry_at"].astext.is_(None),
                    sa.cast(runs.c.payload["retry_at"].astext, sa.DateTime(timezone=True))
                    <= now,
                ),
                sa.or_(jobs.c.lease_until.is_(None), jobs.c.lease_until <= now),
            )
            .order_by(jobs.c.created_at, jobs.c.id)
            .limit(1)
            .with_for_update(of=jobs, skip_locked=True)
        )
        job = db.execute(stmt).mappings().first()
        if not job:
            return None
        owner = uuid4()
        generation = job["generation"] + 1
        scope = Scope(job["project_id"], job["actor_id"], "editor")
        db.execute(
            jobs.update()
            .where(jobs.c.id == job["id"])
            .values(lease_owner=owner, lease_until=now + TTL, generation=generation)
        )
        scope.record(db, "run.claim" if generation == 1 else "run.reclaim", job["run_id"])
        return Lease(job["run_id"], scope, owner, generation)


def locked(db: sa.Connection, lease: Lease) -> sa.RowMapping | None:
    row = (
        db.execute(
            sa.select(runs, jobs.c.lease_until)
            .join(jobs, jobs.c.run_id == runs.c.id)
            .where(
                runs.c.id == lease.run,
                runs.c.project_id == lease.scope.project,
                jobs.c.lease_owner == lease.owner,
                jobs.c.generation == lease.generation,
                runs.c.state.in_(ACTIVE),
            )
            .with_for_update()
        )
        .mappings()
        .first()
    )
    return row if row and row["lease_until"] > clock(db) else None


def renew(db: sa.Connection, lease: Lease, active: bool) -> None:
    db.execute(
        jobs.update()
        .where(
            jobs.c.run_id == lease.run,
            jobs.c.lease_owner == lease.owner,
            jobs.c.generation == lease.generation,
        )
        .values(
            lease_owner=lease.owner if active else None,
            lease_until=clock(db) + TTL if active else None,
        )
    )


def adapter(store: Store, spec: Body, binding: Binding | None) -> EndpointAdapter:
    tkn, m = t.tokens, t.memberships
    actor = store.scope.actor
    stmt = (
        sa.select(tkn.c.id)
        .select_from(
            tkn.join(t.principals, t.principals.c.id == tkn.c.principal_id)
            .join(m, m.c.principal_id == tkn.c.principal_id)
            .join(t.projects, t.projects.c.id == m.c.project_id)
        )
        .where(
            tkn.c.id == UUID(spec["grant"]),
            tkn.c.principal_id == actor,
            tkn.c.profile == spec["profile"],
            tkn.c.revoked_at.is_(None),
            tkn.c.expires_at > sa.func.clock_timestamp(),
            m.c.active,
            m.c.project_id == store.scope.project,
            m.c.role.in_(("admin", "editor")),
            ~t.projects.c.archived,
            t.principals.c.active,
        )
    )
    if not store.db.scalar(stmt):
        raise Denied()
    data = Start.model_validate(spec["request"])
    cfg = spec["settings"]
    if cfg["adapter"] == "simulator-v1":
        return Local(
            RunSimulator(
                seed=data.seed,
                window=int(spec["stream"])
                if "stream" in spec
                else int(data.kind != "baseline"),
                scenario=data.scenario,
                percent=data.percent,
            )
        )
    b = validate_binding(store, data.endpoint_revision_id, cfg, binding)
    if (
        cfg["generation"] != b.generation
        or cfg["origin"] != b.chat.url
        or cfg["capabilities"] != b.chat.capabilities.model_dump()
    ):
        raise Denied()
    return b.chat


@dataclass(frozen=True)
class Call:
    lease: Lease
    attempt: UUID
    adapter: EndpointAdapter
    plan: Plan
    probe: Probe
    index: int
    position: int
    spec: Body


def reserve(engine: sa.Engine, lease: Lease, binding: Binding | None = None) -> Call | None:
    with engine.begin() as db:
        row = locked(db, lease)
        if not row:
            return None
        store = Store(db, lease.scope)
        plan = store.get(plans, row["plan_id"])
        spec = plan["payload"]
        p = Progress.model_validate(row["payload"])
        now = clock(db)
        if p.in_flight_generation == lease.generation:
            return None
        p.in_flight_generation = None
        if p.retry_at and p.retry_at > now:
            renew(db, lease, False)
            return None

        def stop(state: str, reason: str) -> None:
            save(store, lease.run, p, state, reason)
            renew(db, lease, False)

        from flightrec.db.v2 import baselines
        from flightrec.db.v4 import schedules, slots

        scheduled = db.execute(
            sa.select(
                slots.c.slot,
                schedules.c.enabled,
                schedules.c.expires_at,
                schedules.c.payload,
                baselines.c.state,
                baselines.c.expires_at.label("expiry"),
            )
            .join(schedules, slots.c.schedule_id == schedules.c.id)
            .join(baselines, schedules.c.baseline_id == baselines.c.id)
            .where(slots.c.run_id == lease.run, slots.c.project_id == lease.scope.project)
        ).first()
        if scheduled and (
            not scheduled.enabled
            or scheduled.state != "approved"
            or now
            >= min(
                scheduled.expires_at,
                scheduled.expiry,
                scheduled.slot + timedelta(minutes=scheduled.payload["settings"]["minutes"]),
            )
        ):
            stop("cancelled", "schedule_expired")
            return None
        if p.attempt >= 3:
            stop("partial" if p.successful else "failed", "attempts_lost")
            return None
        if p.calls >= plan["call_cap"] or p.charged + spec["bound"] > plan["token_cap"]:
            stop("budget_exhausted", "reservation_denied")
            return None
        try:
            client = adapter(store, spec, binding)
        except Denied:
            stop("partial" if p.successful else "failed", "authorization_lost")
            return None
        suite = Suite.model_validate_json(
            json.dumps(store.get(t.suite_revisions, plan["suite_revision_id"])["definition"])
        )
        context = Plan(
            id=lease.run,
            at=row["created_at"],
            suite=suite,
            analysis=suite.kernel,
            endpoint=str(plan["endpoint_revision_id"]),
        )
        pos, index = divmod(p.done, suite.repetitions)
        probe = suite.probes[pos]
        counts = p.counts.setdefault(
            probe.name, dict(attempts=0, successful=0, eligible=0, excluded=0, failed=0)
        )
        counts["attempts"] += 1
        p.in_flight_generation = lease.generation
        p.calls += 1
        p.attempt += 1
        p.unknown_attempts += 1
        p.charged += spec["bound"]
        p.started_at = p.started_at or now
        p.retry_at = None
        a = store.add(
            attempts,
            run_id=lease.run,
            slot=p.done,
            number=p.attempt,
            reserved=spec["bound"],
            outcome="unconfirmed",
        )
        save(store, lease.run, p, "running", "reserved")
        renew(db, lease, True)
        return Call(lease, a["id"], client, context, probe, index, pos, spec)


def persist(store: Store, c: Call, s: Observation, p: Progress) -> None:
    oid = uuid5(c.plan.id, f"{c.probe.name}/{c.index}")
    probe_id = UUID(c.spec["probes"][c.position])
    results = [evaluate(k, s) for k in c.probe.contracts]
    failed = [i for i, r in enumerate(results) if r.status == "fail"]
    sample = Sample(
        id=oid,
        probe_revision_id=probe_id,
        sample_index=s.index,
        status=s.status,
        attempts=p.attempt,
        eligible=s.eligible,
        latency_ms=s.latency_ms,
        tokens=s.tokens,
        finish=s.finish,
        payload_state="omitted",
        failed_contracts=failed,
    )
    base = dict(project_id=store.scope.project, actor_id=store.scope.actor)
    store.db.execute(
        observations.insert().values(
            **base,
            id=oid,
            run_id=c.plan.id,
            probe_revision_id=probe_id,
            sample_index=s.index,
            status=s.status,
            payload=sample.model_dump(mode="json"),
        )
    )
    store.db.execute(
        contracts.insert(),
        [
            dict(
                base,
                id=uuid4(),
                observation_id=oid,
                contract_revision_id=UUID(c.spec["contracts"][c.position][i]),
                verdict=r.status,
                payload=dict(reason=r.reason, critical=c.probe.contracts[i].critical),
            )
            for i, r in enumerate(results)
        ],
    )
    signals = []
    for f in extract(c.probe, s):
        value = f.model_dump()
        if f.key in ("tool", "label"):
            value.update(value=None, omitted=True)
        signals.append(value)
    store.add(
        features,
        observation_id=oid,
        extractor_revision="features-v1",
        payload=dict(signals=signals),
    )
    counts = p.counts[c.probe.name]
    counts["successful"] += int(s.status == "ok")
    counts["eligible"] += int(s.eligible)
    counts["failed"] += int(s.status != "ok")
    counts["excluded"] += int(not s.eligible)
    p.done += 1
    p.attempt = 0
    p.successful += int(s.status == "ok")
    p.eligible += int(s.eligible)


def complete(engine: sa.Engine, c: Call, reply: Reply) -> bool:
    lease = c.lease
    with engine.begin() as db:
        row = locked(db, lease)
        if not row:
            return False
        store = Store(db, lease.scope)
        p = Progress.model_validate(row["payload"])
        p.in_flight_generation = None
        s = reply.sample
        if (s.run_id, s.probe, s.index) != (lease.run, c.probe.name, c.index):
            raise ValueError("slot mismatch")
        updated = db.scalar(
            attempts.update()
            .where(
                attempts.c.id == c.attempt,
                attempts.c.outcome == "unconfirmed",
                attempts.c.slot == p.done,
                attempts.c.number == p.attempt,
            )
            .values(used=s.tokens, outcome=s.status)
            .returning(attempts.c.id)
        )
        if not updated:
            return False
        if s.tokens is not None:
            p.known_tokens += s.tokens
            p.unknown_attempts -= 1
            p.charged += s.tokens - c.spec["bound"]
        reason = reply.reason
        state = "running"
        if (
            reply.retryable
            and p.attempt < 3
            and (s.tokens is None or s.tokens <= c.spec["bound"])
        ):
            delay = max(reply.retry_after, 2 ** (p.attempt - 1) + secrets.randbelow(500) / 1000)
            p.retry_at = clock(db) + timedelta(seconds=delay)
        else:
            persist(store, c, s, p)
            if s.tokens is not None and s.tokens > c.spec["bound"]:
                state, reason = "budget_exhausted", "estimate_exceeded"
            elif p.done == p.total or reason in (
                "auth",
                "credential_unavailable",
                "policy_denied",
                "redirect",
                "adapter_error",
            ):
                state = (
                    "completed"
                    if p.successful == p.total
                    else "partial"
                    if p.successful
                    else "failed"
                )
        save(store, lease.run, p, state, reason)
        renew(db, lease, state == "running")
        return state == "running"


def step(engine: sa.Engine, lease: Lease, binding: Binding | None = None) -> bool:
    c = reserve(engine, lease, binding)
    if c is None:
        return False
    return complete(engine, c, c.adapter.invoke(c.plan, c.probe, c.index))
