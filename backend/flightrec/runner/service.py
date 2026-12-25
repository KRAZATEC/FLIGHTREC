"""Project writes run under the project lock acquired by authorize(write=True)."""

import json
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4

import sqlalchemy as sa

from flightrec.db import v1 as t
from flightrec.db.access import Denied, Identity
from flightrec.db.repository import Body, Store, fingerprint
from flightrec.db.v2 import jobs, plans, runs
from flightrec.domain import Suite
from flightrec.endpoints import SIM
from flightrec.endpoints.chat import Chat
from flightrec.runner import Estimate, Progress, Start, Status

ACTIVE = ("queued", "running")


@dataclass(frozen=True)
class Binding:
    revision: UUID
    credential: UUID
    generation: int
    chat: Chat


def clock(db: sa.Connection) -> datetime:
    result: datetime = db.execute(sa.select(sa.func.clock_timestamp())).scalar_one()
    return result


def validate_binding(store: Store, revision: UUID, config: Body, b: Binding | None) -> Binding:
    if not b or b.revision != revision or config["credential_id"] != str(b.credential):
        raise Denied(403)
    ref = store.get(t.credentials, b.credential)
    if (
        ref["generation"] != b.generation
        or ref["revoked_at"]
        or b.chat.model != config["model"]
        or b.chat.temperature != config["temperature"]
    ):
        raise Denied(403)
    return b


def status(store: Store, item: UUID) -> Status:
    r = store.get(runs, item)
    plan = store.get(plans, r["plan_id"])
    return Status(
        id=item,
        kind=r["kind"],
        state=r["state"],
        progress=r["payload"],
        plan_id=r["plan_id"],
        call_cap=plan["call_cap"],
        token_cap=plan["token_cap"],
        token_bound=plan["payload"]["bound"],
    )


def estimate(suite: Suite) -> Estimate:
    total = len(suite.probes) * suite.repetitions
    bound = max(len(p.prompt.encode()) + 512 + p.max_tokens for p in suite.probes)
    return Estimate(
        slots=total, per_attempt=bound, initial_tokens=total * bound, max_attempts=3 * total
    )


def enqueue(store: Store, user: Identity, data: Start, binding: Binding | None) -> Status:
    store.scope.require("admin", "editor")
    project = store.scope.project
    request = data.model_dump(mode="json")
    previous = (
        store.db.execute(
            sa.select(runs).where(
                runs.c.project_id == project, runs.c.idempotency_key == data.idempotency_key
            )
        )
        .mappings()
        .first()
    )
    if previous:
        if store.get(plans, previous["plan_id"])["payload"]["request"] != request:
            raise Denied(409)
        return status(store, previous["id"])
    if (
        store.db.execute(
            sa.select(sa.func.count())
            .select_from(runs)
            .where(runs.c.project_id == project, runs.c.state.in_(ACTIVE))
        ).scalar_one()
        >= 32
    ):
        raise Denied(409)
    endpoint = store.get(t.endpoint_revisions, data.endpoint_revision_id)
    config = endpoint["definition"]
    revision = store.get(t.suite_revisions, data.suite_revision_id)
    suite = Suite.model_validate_json(json.dumps(revision["definition"]))
    if any(p.max_tokens > config["max_tokens"] for p in suite.probes):
        raise ValueError("output limit")
    caps = SIM
    generation = None
    origin = None
    if config["adapter"] == "chat-v1":
        if (
            suite.repetitions > 120
            or data.call_cap > 1080
            or any(p.name != p.family for p in suite.probes)
        ):
            raise ValueError("expanded sampling is simulator-only")
        b = validate_binding(store, data.endpoint_revision_id, config, binding)
        caps = b.chat.capabilities
        generation = b.generation
        origin = b.chat.url
        if (
            data.seed
            or data.scenario != "unchanged"
            or data.percent != 100
            or (not caps.tools and any(p.name == "support" for p in suite.probes))
        ):
            raise ValueError("unsupported chat setting")
    elif (
        config["adapter"] != "simulator-v1"
        or config["temperature"]
        or config["credential_id"]
        or data.scenario in ("changed", "sparse")
    ):
        raise ValueError("unsupported simulator setting")
    quote = estimate(suite)
    total, bound = quote.slots, quote.per_attempt
    if data.call_cap < total or data.token_cap < total * bound:
        raise ValueError("insufficient initial budget")

    def children(table: sa.Table, field: str, key: UUID) -> list[str]:
        return [
            str(x)
            for x in store.db.scalars(
                sa.select(table.c.id)
                .where(table.c.project_id == project, table.c[field] == key)
                .order_by(table.c.position)
            )
        ]

    probes = children(t.probe_revisions, "suite_revision_id", data.suite_revision_id)
    contracts = [children(t.contract_revisions, "probe_revision_id", UUID(p)) for p in probes]
    controls = dict(
        suite=revision["digest"],
        suite_revision=str(data.suite_revision_id),
        extractor="features-v1",
        analysis=suite.kernel,
        seed=data.seed,
        sampling="serial-v2",
    )
    settings = dict(
        config,
        revision=str(data.endpoint_revision_id),
        generation=generation,
        origin=origin,
        capabilities=caps.model_dump(),
        region=None,
        top_p=None,
    )
    payload = dict(
        request=request,
        stream=str(uuid4().int),
        grant=str(user.token_id),
        profile=user.profile,
        endpoint=str(endpoint["endpoint_id"]),
        suite=str(revision["suite_id"]),
        controls=controls,
        settings=settings,
        probes=probes,
        contracts=contracts,
        bound=bound,
        digest=fingerprint(dict(settings=settings, controls=controls)),
    )
    plan = store.add(
        plans,
        endpoint_revision_id=data.endpoint_revision_id,
        suite_revision_id=data.suite_revision_id,
        call_cap=data.call_cap,
        token_cap=data.token_cap,
        payload=payload,
    )
    run = store.add(
        runs,
        plan_id=plan["id"],
        kind=data.kind,
        idempotency_key=data.idempotency_key,
        state="queued",
        payload=Progress(total=total).model_dump(mode="json"),
    )
    store.add(jobs, run_id=run["id"])
    store.scope.record(store.db, "run.enqueue", run["id"])
    return status(store, run["id"])


def save(store: Store, item: UUID, p: Progress, state: str, reason: str) -> None:
    import json
    import logging

    p.reason = reason
    if state not in ACTIVE:
        logging.getLogger("flightrec").warning(
            json.dumps(
                dict(
                    event="run.end",
                    state=state,
                    calls=p.calls,
                    eligible=p.eligible,
                    charged=p.charged,
                )
            )
        )
        p.retry_at = None
        p.in_flight_generation = None
        p.ended_at = clock(store.db)
        store.scope.record(store.db, "run." + state, item)
    store.db.execute(
        runs.update()
        .where(runs.c.project_id == store.scope.project, runs.c.id == item)
        .values(state=state, payload=p.model_dump(mode="json"))
    )


def cancel(store: Store, item: UUID) -> Status:
    store.scope.require("admin", "editor")
    store.db.execute(
        sa.select(runs.c.id)
        .where(runs.c.id == item, runs.c.project_id == store.scope.project)
        .with_for_update()
    )
    current = status(store, item)
    if current.state in ACTIVE:
        save(store, item, current.progress, "cancelled", "operator_cancel")
    return status(store, item)
