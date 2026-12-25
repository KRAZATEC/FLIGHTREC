"""Exercise the ASGI boundary and real SQL within a rolled-back test transaction."""

import asyncio
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
import sqlalchemy as sa
import yaml

from flightrec.api import application, ready
from flightrec.api.routes import transaction
from flightrec.db import v1 as t
from flightrec.db.access import Denied, authenticate, bootstrap

PREFIX = "/api/v1/projects"
SUITE = yaml.safe_load(
    (Path(__file__).resolve().parents[3] / "examples/suites/dev.yaml").read_bytes()
)
ENDPOINT = {"name": "internal", "definition": {"model": "synthetic"}}


class Client:
    def __init__(self, engine: sa.Engine, db: sa.Connection):
        self.app = application(engine, "dev")

        def nested() -> Iterator[sa.Connection]:
            with db.begin_nested():
                yield db

        self.app.dependency_overrides[transaction] = nested
        self.key = bootstrap(db, "dev")

    def call(
        self,
        method: str,
        path: str,
        expected: int = 200,
        *,
        key: str | None = None,
        **kwargs: Any,
    ) -> Any:
        headers = kwargs.pop("headers", {})
        if key != "":
            headers["Authorization"] = "Bearer " + (key or self.key)

        async def send() -> httpx.Response:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                base_url="http://localhost",
                trust_env=False,
            ) as client:
                return await client.request(method, path, headers=headers, **kwargs)

        r = asyncio.run(send())
        assert r.status_code == expected, (method, path, r.status_code)
        assert r.headers["cache-control"] == "no-store"
        UUID(r.headers["x-request-id"])
        if expected == 204:
            assert not r.content
            return None
        if r.headers.get("content-type") == "application/zip":
            return r.content
        data = r.json()
        if expected >= 400:
            assert set(data) == {"request_id", "code", "message", "details"}
            assert data["request_id"] == r.headers["x-request-id"]
            assert data["details"] == {}
        return data

    def project(self, name: str = "demo") -> str:
        return PREFIX + "/" + str(self.call("POST", PREFIX, 201, json={"name": name})["id"])

    def grant(self, p: str, role: str) -> dict[str, Any]:
        result: dict[str, Any] = self.call("POST", p + "/tokens", 201, json={"role": role})
        return result


@pytest.fixture
def api(engine: sa.Engine, db: sa.Connection) -> Client:
    return Client(engine, db)


def test_bootstrap_and_health(api: Client, db: sa.Connection) -> None:
    assert ready(db, "dev") and not ready(db, "production")
    assert api.call("GET", "/health/live", key="") == {"status": "ok"}
    # Health probes have their own connection and cannot see the uncommitted bootstrap.
    api.call("GET", "/health/ready", 503, key="")
    with pytest.raises(ValueError):
        bootstrap(db, "dev")
    with pytest.raises(Denied):
        authenticate(db, "production", api.key)
    assert api.call("GET", "/api/v1/auth/me")["project_id"] is None
    new = bootstrap(db, "dev", rotate=True)
    api.call("GET", PREFIX, 401)
    api.call("GET", PREFIX, key=new)


def test_projects(api: Client) -> None:
    api.call("GET", PREFIX, 401, key="")
    api.call("GET", PREFIX, 401, key="bogus")
    p = api.project()
    api.project("second")
    assert len(api.call("GET", PREFIX + "?limit=1&offset=1")) == 1
    assert api.call("PATCH", p, json={"name": "renamed"})["name"] == "renamed"
    assert api.call("GET", p)["name"] == "renamed"
    api.call("DELETE", p, 204)
    api.call("GET", p, 404)
    assert len(api.call("GET", PREFIX)) == 1


def test_roles_and_tokens(api: Client, db: sa.Connection) -> None:
    p = api.project()
    viewer = api.grant(p, "viewer")
    editor = api.grant(p, "editor")["token"]
    admin = api.grant(p, "admin")["token"]
    for k in (viewer["token"], editor):
        api.call("POST", PREFIX, 403, key=k, json={"name": "test"})
        api.call("PATCH", p, 403, key=k, json={"name": "test"})
        api.call("DELETE", p, 403, key=k)
        api.call("POST", p + "/endpoints", 403, key=k, json=ENDPOINT)
        api.call("GET", p + "/tokens", 403, key=k)
        api.call("POST", p + "/credentials", 403, key=k, json={})
        api.call("POST", p + "/tokens", 403, key=k, json={"role": "admin"})
    api.call("POST", p + "/tokens", 403, key=admin, json={"role": "admin"})
    api.call("POST", p + "/endpoints", 201, key=admin, json=ENDPOINT)
    data = {"name": "demo", "definition": SUITE}
    api.call("POST", p + "/suites", 403, key=viewer["token"], json=data)
    resource = api.call("POST", p + "/suites", 201, key=editor, json=data)
    history = p + "/suites/" + resource["resource_id"] + "/revisions"
    api.call("GET", history, key=viewer["token"])
    api.call("POST", history, 403, key=viewer["token"], json=SUITE)
    api.call("DELETE", p + "/tokens/" + viewer["id"], 204)
    api.call("GET", p, 401, key=viewer["token"])
    expired = api.grant(p, "editor")
    db.execute(
        t.tokens.update()
        .where(t.tokens.c.id == UUID(expired["id"]))
        .values(
            created_at=sa.text("now()-interval '2 hours'"),
            expires_at=sa.text("now()-interval '1 hour'"),
        )
    )
    api.call("GET", p, 401, key=expired["token"])
    assert editor not in str(api.call("GET", p + "/tokens"))
    assert db.execute(sa.select(sa.func.count()).select_from(t.audit)).scalar_one() >= 7


@pytest.mark.parametrize("kind", ["endpoints", "suites"])
def test_scope_and_revisions(api: Client, db: sa.Connection, kind: str) -> None:
    p, q = api.project(), api.project("other")
    token = api.grant(p, "admin")["token"]
    assert len(api.call("GET", PREFIX, key=token)) == 1
    api.call("GET", q, 404, key=token)
    api.call("GET", q + "/" + kind, 404, key=token)
    data = ENDPOINT if kind == "endpoints" else {"name": "demo", "definition": SUITE}
    first = api.call("POST", p + "/" + kind, 201, key=token, json=data)
    foreign = api.call("POST", q + "/" + kind, 201, json=data)
    assert first["digest"] == foreign["digest"]
    assert len(first["digest"]) == 64
    assert "definition" not in first
    parent = p + "/" + kind + "/" + first["resource_id"]
    history = parent + "/revisions"
    other = p + "/" + kind + "/" + foreign["resource_id"]
    assert api.call("GET", parent, key=token)["name"] == data["name"]
    assert len(api.call("GET", p + "/" + kind, key=token)) == 1
    for url in (
        other,
        other + "/revisions",
        history + "/" + foreign["id"],
        other + "/revisions/" + first["id"],
    ):
        api.call("GET", url, 404, key=token)
    api.call("POST", other + "/revisions", 404, key=token, json=data["definition"])
    api.call("POST", history, 409, key=token, json=data["definition"])
    changed = (
        {"model": "synthetic", "temperature": 0.5}
        if kind == "endpoints"
        else dict(SUITE, repetitions=59)
    )
    second = api.call("POST", history, 201, key=token, json=changed)
    assert second["digest"] != first["digest"]
    assert api.call("GET", history + "/" + first["id"], key=token) == first
    assert len(api.call("GET", history, key=token)) == 2
    table = t.endpoint_revisions if kind == "endpoints" else t.suite_revisions
    if kind == "suites":
        assert db.scalar(sa.select(sa.func.count()).select_from(t.probe_revisions)) == 9
        assert db.scalar(sa.select(sa.func.count()).select_from(t.contract_revisions)) == 27
    for stmt in (table.update().values(definition={}), table.delete()):
        with pytest.raises(sa.exc.IntegrityError), db.begin_nested():
            db.execute(stmt.where(table.c.id == UUID(first["id"])))


def test_credentials(api: Client, db: sa.Connection) -> None:
    p, q = api.project(), api.project("second")
    ref = api.call("POST", p + "/credentials", 201, json={})["id"]
    url = p + "/credentials/" + ref
    assert api.call("POST", url + "/rotate", json={})["generation"] == 2
    api.call("POST", q + "/credentials/" + ref + "/rotate", 404, json={})
    data = {"name": "bound", "definition": {"model": "demo", "credential_id": ref}}
    api.call("POST", q + "/endpoints", 404, json=data)
    created = api.call("POST", p + "/endpoints", 201, json=data)
    assert ref not in str(created)
    api.call("DELETE", url, 204)
    api.call("POST", url + "/rotate", 404, json={})
    api.call("POST", p + "/endpoints", 404, json={**data, "name": "new"})
    assert len(api.call("GET", p + "/endpoints")) == 1
    assert len(api.call("GET", q + "/endpoints")) == 0
    other = api.grant(q, "viewer")
    api.call("DELETE", p + "/tokens/" + other["id"], 404)
    api.call("GET", q, key=other["token"])


def test_composite_constraint(api: Client, db: sa.Connection) -> None:
    p, q = api.project(), api.project("other")
    a = api.call("POST", p + "/endpoints", 201, json=ENDPOINT)
    b = api.call("POST", q + "/credentials", 201, json={})
    with pytest.raises(sa.exc.IntegrityError), db.begin_nested():
        db.execute(
            t.endpoint_revisions.insert().values(
                id=uuid4(),
                project_id=UUID(p.split("/")[-1]),
                actor_id=UUID(a["actor_id"]),
                endpoint_id=UUID(a["resource_id"]),
                credential_id=UUID(b["id"]),
                definition={},
                digest="a" * 64,
            )
        )


def test_commit_reconnect_and_production_guard(
    committed: sa.Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    from flightrec.api import create_app

    monkeypatch.setattr("flightrec.api.database", lambda: committed)
    monkeypatch.setattr("flightrec.api.profile", lambda _: "production")
    with pytest.raises(RuntimeError):
        create_app()
    with committed.begin() as conn:
        client = Client(committed, conn)
    client.app = application(committed, "dev")
    assert client.call("GET", "/health/ready", key="") == {"status": "ok"}
    project = client.project()
    record = client.call("POST", project + "/endpoints", 201, json=ENDPOINT)
    committed.dispose()
    with pytest.raises(RuntimeError):
        create_app()
    client.app = application(committed, "dev")
    assert (
        client.call("GET", project + "/endpoints/" + record["resource_id"])["name"]
        == "internal"
    )


def test_sentinel_and_defensive_inputs(
    api: Client, db: sa.Connection, caplog: pytest.LogCaptureFixture
) -> None:
    import json
    from copy import deepcopy

    from flightrec.db.v2 import metadata

    marker = "sk-" + "synthetic-sentinel-123456789"
    p = api.project()
    scoped = api.grant(p, "viewer")["token"]
    for path, body in (
        ("/credentials", {"api_key": marker}),
        ("/endpoints", {"name": "one", "definition": {"model": marker}}),
        (
            "/endpoints",
            {"name": "one", "definition": {"model": "demo", "url": "https://example.invalid"}},
        ),
        ("/tokens", {"role": "owner"}),
    ):
        result = api.call("POST", p + path, 422, json=body)
        assert marker not in str(result)
    suite = deepcopy(SUITE)
    suite["probes"][0]["prompt"] = "synthetic " + marker
    assert marker not in str(
        api.call("POST", p + "/suites", 422, json={"name": "demo", "definition": suite})
    )
    suite = deepcopy(SUITE)
    suite["probes"][0]["contracts"][0]["definition"]["$ref"] = "https://example.invalid"
    api.call("POST", p + "/suites", 422, json={"name": "demo", "definition": suite})
    assert not api.call("GET", p + "/suites")
    assert not api.call("GET", p + "/endpoints")
    for table in metadata.tables.values():
        for row in db.execute(sa.select(table)):
            serialized = json.dumps(dict(row._mapping), default=str)
            assert all(value not in serialized for value in (marker, scoped, api.key))
    assert all(value not in caplog.text for value in (marker, scoped, api.key))


@pytest.mark.parametrize(
    ("body", "status"),
    [
        (b'{"name":"a","name":"b"}', 422),
        (b'{"name":"a","extra":42}', 422),
        (b'{"name":NaN}', 422),
        (b"{", 422),
        (b"\xff", 422),
        (b"[" * 30 + b"]" * 30, 422),
        (b"x" * 65537, 413),
    ],
)
def test_bad_wire_payload(api: Client, body: bytes, status: int) -> None:
    api.call("POST", PREFIX, status, content=body, headers={"Content-Type": "application/json"})


def test_request_boundary(api: Client) -> None:
    api.call("POST", PREFIX, 415, content="abc")
    api.call("GET", PREFIX + "?limit=101", 422)
    api.call("GET", PREFIX + "?offset=-1", 422)
    api.call("GET", PREFIX + "?limit=2&limit=3", 400)
    api.call("GET", PREFIX + "?token=fake", 400)
    api.call("GET", PREFIX, 401, key="", headers={"Cookie": "flightrec=" + api.key})
    api.call(
        "POST",
        PREFIX,
        403,
        json={"name": "change"},
        headers={"Origin": "https://example.invalid"},
    )
    api.call("GET", "/missing", 404)
    assert not api.call("GET", PREFIX)


def test_access_after_membership_disabled(api: Client, db: sa.Connection) -> None:
    project = api.project()
    issued = api.grant(project, "editor")
    rows = api.call("GET", project + "/tokens")
    principal = next(r["principal_id"] for r in rows if r["id"] == issued["id"])
    db.execute(
        t.memberships.update()
        .where(t.memberships.c.principal_id == UUID(principal))
        .values(active=False)
    )
    assert api.call("GET", PREFIX, key=issued["token"]) == []
    api.call("GET", project, 404, key=issued["token"])
    api.call(
        "POST",
        project + "/suites",
        404,
        key=issued["token"],
        json={"name": "s", "definition": SUITE},
    )


def test_invalid_secret_reference_and_wrong_parent(api: Client) -> None:
    p = api.project()
    first = api.call("POST", p + "/endpoints", 201, json=ENDPOINT)
    second = api.call("POST", p + "/endpoints", 201, json={**ENDPOINT, "name": "other"})
    path = p + "/endpoints/" + first["resource_id"] + "/revisions"
    api.call("GET", path + "/" + second["id"], 404)
    api.call("POST", path, 404, json={"model": "demo", "credential_id": str(uuid4())})
    api.call("POST", path, 422, json={"model": "demo", "temperature": True})
    api.call("POST", path, 422, json={"model": "demo", "adapter": "http"})
    assert api.call("GET", path) == [first]


def execution(engine: sa.Engine, n: int = 1) -> tuple[Client, str, dict[str, Any]]:
    with engine.begin() as db:
        client = Client(engine, db)
    client.app = application(engine, "dev")
    p = client.project()
    e = client.call("POST", p + "/endpoints", 201, json=ENDPOINT)
    definition = dict(SUITE, repetitions=n, probes=SUITE["probes"][:1])
    suite = client.call(
        "POST", p + "/suites", 201, json=dict(name="demo", definition=definition)
    )
    return (
        client,
        p,
        dict(
            endpoint_revision_id=e["id"],
            suite_revision_id=suite["id"],
            kind="baseline",
            idempotency_key="baseline-01",
            call_cap=n + 2,
            token_cap=100000,
        ),
    )


def test_process_loss(committed: sa.Engine) -> None:
    import subprocess
    import sys

    from flightrec.runner.worker import claim, step

    api, p, data = execution(committed, 3)
    run = api.call("POST", p + "/runs", 202, json=data)["id"]
    with committed.connect() as db:
        schema = db.scalar(sa.text("select current_schema()"))
    # The disposable connection settings go to a private pipe, never argv or logs.
    child = subprocess.Popen(  # noqa: S603
        [sys.executable, "-I", str(Path(__file__).with_name("crash_worker.py"))],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert child.stdin and child.stdout
        child.stdin.write(
            json.dumps([committed.url.render_as_string(hide_password=False), schema]) + "\n"
        )
        child.stdin.flush()
        assert child.stdout.readline().strip() == "reserved"
    finally:
        child.kill()
        child.wait(timeout=10)
        if child.stdin:
            child.stdin.close()
        if child.stdout:
            child.stdout.close()
    before = api.call("GET", p + "/runs/" + run + "/samples")
    assert len(before) == 1 and claim(committed) is None
    with committed.begin() as db:
        db.execute(sa.text("UPDATE jobs SET lease_until=now()-interval '1 second'"))
    lease = claim(committed)
    assert lease and lease.generation == 2
    while step(committed, lease):
        pass
    after = api.call("GET", p + "/runs/" + run + "/samples")
    assert before[0] in after and len({r["id"] for r in after}) == len(after) == 3
    progress = api.call("GET", p + "/runs/" + run)["progress"]
    assert progress["calls"] == 4 and progress["unknown_attempts"] == 1


def test_durable_execution(committed: sa.Engine) -> None:
    from concurrent.futures import ThreadPoolExecutor

    from flightrec.runner import worker as w

    api, p, data = execution(committed, 30)
    path = p + "/runs"
    viewer = api.grant(p, "viewer")["token"]
    api.call("POST", path, 403, key=viewer, json=data)
    suite = api.call("GET", p + "/suites")[0]
    quote = api.call(
        "GET",
        p + "/suites/" + suite["id"] + "/revisions/" + data["suite_revision_id"] + "/estimate",
    )
    assert quote["slots"] == 30 and quote["initial_tokens"] == 30 * quote["per_attempt"]
    api.call("POST", path, 422, json=dict(data, call_cap=29))
    api.call("POST", path, 422, json=dict(data, token_cap=100))
    with ThreadPoolExecutor(2) as pool:
        runs = list(pool.map(lambda _: api.call("POST", path, 202, json=data)["id"], range(2)))
        assert runs[0] == runs[1]
        leases = [item for item in pool.map(lambda _: w.claim(committed), range(2)) if item]
    assert len(leases) == 1
    first = leases[0]
    run = path + "/" + runs[0]
    api.call("POST", path, 409, json=dict(data, seed=1))
    api.call("GET", api.project("other") + "/runs/" + runs[0], 404)
    assert w.step(committed, first)
    before = api.call("GET", run + "/samples", key=viewer)
    assert len(before) == 1
    crash = w.reserve(committed, first)
    assert crash
    late = crash.adapter.invoke(crash.plan, crash.probe, crash.index)
    committed.dispose()
    with committed.begin() as db:
        db.execute(sa.text("UPDATE jobs SET lease_until=now()-interval '1 minute'"))
    second = w.claim(committed)
    assert second and second.generation == 2
    assert not w.complete(committed, crash, late)
    while w.step(committed, second):
        pass
    samples = api.call("GET", run + "/samples?limit=100")
    result = api.call("GET", run)
    assert result["state"] == "completed" and result["progress"]["calls"] == 31
    assert result["progress"]["unknown_attempts"] == 1
    assert before[0] in samples and len({s["id"] for s in samples}) == len(samples) == 30
    base = p + "/baselines"
    snap = api.call("POST", base, 201, json=dict(run_id=runs[0]))
    assert snap["state"] == "draft"
    print("Recovery", runs[0], snap["id"], result["progress"])
    url = base + "/" + snap["id"]
    api.call("POST", url + "/approve", 403, key=viewer, json={})
    assert api.call("POST", url + "/approve", json={})["state"] == "approved"
    committed.dispose()
    assert api.call("GET", url)["state"] == "approved"
    with committed.begin() as db, pytest.raises(sa.exc.IntegrityError), db.begin_nested():
        db.execute(sa.text("UPDATE baselines SET payload='{}'"))
    other = api.call("POST", p + "/endpoints", 201, json=dict(ENDPOINT, name="other"))
    for i, (kind, endpoint, seed, expected) in enumerate(
        [
            ("candidate", data["endpoint_revision_id"], 0, "same_config"),
            ("candidate", other["id"], 0, "incompatible"),
            ("release", other["id"], 0, "planned_release"),
            ("release", other["id"], 1, "incompatible"),
        ]
    ):
        cand = api.call(
            "POST",
            path,
            202,
            json=dict(
                data,
                kind=kind,
                idempotency_key="candidate" + str(i),
                endpoint_revision_id=endpoint,
                seed=seed,
            ),
        )["id"]
        compat = api.call("GET", url + "/compatibility/" + cand)
        assert compat["kind"] == expected
        if expected == "incompatible":
            assert compat["reasons"]
        api.call("POST", path + "/" + cand + "/cancel", json={})
    from datetime import UTC, datetime
    from unittest.mock import patch

    with patch(
        "flightrec.runner.baselines.clock", return_value=datetime(2099, 1, 1, tzinfo=UTC)
    ):
        expired = api.call("GET", url + "/compatibility/" + cand)
        assert "expired" in expired["reasons"]
    replacement = base + "/" + api.call("POST", base, 201, json=dict(run_id=runs[0]))["id"]
    api.call("POST", replacement + "/approve", json={})
    assert api.call("GET", url)["state"] == "superseded"
    api.call("POST", replacement + "/revoke", json={})
    assert api.call("GET", replacement)["state"] == "revoked"
    with committed.connect() as db:
        assert not db.scalar(sa.text("SELECT count(*) FROM baseline_heads"))


def test_budget_and_errors(committed: sa.Engine) -> None:
    from flightrec.runner import worker as w

    api, p, data = execution(committed)
    for scenario, calls, state in [
        ("rate_limit", 1, "budget_exhausted"),
        ("timeout", 3, "failed"),
        ("usage", 1, "completed"),
        ("malformed", 1, "completed"),
        ("unchanged", 1, "cancelled"),
    ]:
        start = api.call(
            "POST",
            p + "/runs",
            202,
            json=dict(
                data, idempotency_key="case-" + scenario, scenario=scenario, call_cap=calls
            ),
        )
        url = p + "/runs/" + start["id"]
        lease = w.claim(committed)
        assert lease
        if state == "cancelled":
            api.call("POST", url + "/cancel", json={})
            assert not w.step(committed, lease)
        else:
            while w.step(committed, lease):
                assert api.call("GET", url)["progress"]["retry_at"]
                with committed.begin() as db:
                    db.execute(
                        sa.text(
                            "UPDATE runs SET payload=payload-'retry_at' WHERE state='running'"
                        )
                    )
        res = api.call("GET", url)
        assert res["state"] == state
        progress = res["progress"]
        assert progress["calls"] == (0 if state == "cancelled" else calls)
        if scenario in ("usage", "rate_limit", "timeout"):
            assert (
                progress["charged"] == calls * res["token_bound"]
                and progress["unknown_attempts"] == calls
            )
        if scenario == "malformed":
            sample = api.call("GET", url + "/samples")[0]
            assert sample["status"] == "ok" and 0 in sample["failed_contracts"]
        api.call("POST", p + "/baselines", 409, json=dict(run_id=start["id"]))
        print(scenario, state, progress["calls"], progress["charged"])
    with committed.connect() as db:
        assert db.scalar(
            sa.text("SELECT count(*) FROM contract_results WHERE verdict='not_applicable'")
        )


def test_mock_chat(committed: sa.Engine) -> None:
    from unittest.mock import Mock

    from flightrec.endpoints.chat import Chat
    from flightrec.endpoints.egress import ROUTE, Policy, Wire
    from flightrec.runner import worker as w
    from flightrec.runner.service import Binding

    api, p, data = execution(committed, 2)
    cred = api.call("POST", p + "/credentials", 201, json={})
    endpoint = api.call(
        "POST",
        p + "/endpoints",
        201,
        json=dict(
            name="mock",
            definition=dict(adapter="chat-v1", model="fixture", credential_id=cred["id"]),
        ),
    )
    data["endpoint_revision_id"] = endpoint["id"]
    path = p + "/runs"
    api.call("POST", path, 403, json=data)
    wire = Mock()
    marker = "NEVER_SAVE_this_fixture"
    wire.post.side_effect = [
        Wire(
            200,
            b'{"choices":[{"message":{"content":"NEVER_SAVE_this_fixture"},"finish_reason":"stop"}],"usage":{"total_tokens":77}}',
        ),
        Wire(401, b"never"),
        Wire(200, b"invalid"),
        Wire(403, b"never"),
    ]
    chat = Chat(
        Policy("api.example.org"),
        "https://api.example.org" + ROUTE,
        lambda _: ["8.8.8.8"],
        wire,
        lambda: marker,
        "fixture",
        0.0,
    )
    binding = Binding(UUID(endpoint["id"]), UUID(cred["id"]), cred["generation"], chat)
    api.app.state.chat_binding = binding
    api.call("POST", path, 422, json=dict(data, seed=1))
    for state in ("partial", "failed"):
        url = (
            path
            + "/"
            + api.call("POST", path, 202, json=dict(data, idempotency_key="mock-run-" + state))[
                "id"
            ]
        )
        lease = w.claim(committed)
        assert lease and w.step(committed, lease, binding)
        assert not w.step(committed, lease, binding)
        result = api.call("GET", url)
        assert result["state"] == state and result["progress"]["calls"] == 2
        assert result["progress"]["reason"] == "auth"
        if state == "partial":
            assert (
                result["progress"]["known_tokens"] == 77
                and result["progress"]["unknown_attempts"] == 1
            )
        else:
            assert "invalid_response" in [
                s["status"] for s in api.call("GET", url + "/samples")
            ]
    url = path + "/" + api.call("POST", path, 202, json=data)["id"]
    api.call("POST", p + "/credentials/" + cred["id"] + "/rotate", json={})
    lease = w.claim(committed)
    assert lease and not w.step(committed, lease, binding)
    assert api.call("GET", url)["progress"]["calls"] == 0
    assert wire.post.call_count == 4
    with committed.connect() as db:
        for table in (
            "runs",
            "observations",
            "attempts",
            "contract_results",
            "feature_results",
            "audit_events",
            "execution_plans",
        ):
            from flightrec.db.v3 import metadata

            assert marker not in str(db.execute(sa.select(metadata.tables[table])).all())


def test_concurrency_and_token_ceiling(committed: sa.Engine) -> None:
    from concurrent.futures import ThreadPoolExecutor

    from flightrec.runner import worker as w

    api, p, data = execution(committed)
    path = p + "/runs"
    editor = api.grant(p, "editor")
    first = api.call("POST", path, 202, key=editor["token"], json=data)
    api.call("DELETE", p + "/tokens/" + editor["id"], 204)
    lease = w.claim(committed)
    assert lease and not w.step(committed, lease)
    assert (
        api.call("GET", path + "/" + first["id"])["progress"]["reason"] == "authorization_lost"
    )
    limited = dict(
        data,
        scenario="rate_limit",
        token_cap=first["token_bound"],
        idempotency_key="rate-limit",
    )
    run = api.call("POST", path, 202, json=limited)
    lease = w.claim(committed)
    assert lease
    api.call("POST", path, 202, json=dict(data, idempotency_key="another-key"))
    assert w.claim(committed) is None
    with ThreadPoolExecutor(2) as pool:
        calls = [c for c in pool.map(lambda _: w.reserve(committed, lease), range(2)) if c]
    assert len(calls) == 1
    c = calls[0]
    assert w.complete(committed, c, c.adapter.invoke(c.plan, c.probe, c.index))
    with committed.begin() as db:
        db.execute(sa.text("UPDATE runs SET payload=payload-'retry_at' WHERE state='running'"))
    assert not w.step(committed, lease)
    result = api.call("GET", path + "/" + run["id"])
    assert result["state"] == "budget_exhausted" and result["progress"]["calls"] == 1
    assert result["progress"]["charged"] == run["token_cap"]


def test_critical_failure_blocks_snapshot(committed: sa.Engine) -> None:
    from flightrec.runner import worker as w

    api, p, data = execution(committed, 30)
    run = api.call("POST", p + "/runs", 202, json=dict(data, scenario="missing"))
    lease = w.claim(committed)
    assert lease
    while w.step(committed, lease):
        pass
    assert api.call("GET", p + "/runs/" + run["id"])["progress"]["eligible"] == 30
    api.call("POST", p + "/baselines", 409, json=dict(run_id=run["id"]))
    assert not api.call("GET", p + "/baselines")


def test_gate_flow(committed: sa.Engine) -> None:
    from flightrec.runner.worker import claim, step

    api, p, data = execution(committed, 30)

    def run(kind: str, scenario: str) -> str:
        item = api.call(
            "POST",
            p + "/runs",
            202,
            json=dict(data, kind=kind, scenario=scenario, idempotency_key=uuid4().hex),
        )
        lease = claim(committed)
        assert lease
        while step(committed, lease):
            pass
        return str(item["id"])

    base = api.call(
        "POST", p + "/baselines", 201, json=dict(run_id=run("baseline", "baseline"))
    )["id"]
    api.call("POST", p + "/baselines/" + base + "/approve", json={})
    path = p + "/comparisons"
    graph = api.call(
        "POST",
        p + "/graphs/demo",
        201,
        json=dict(
            endpoint_id=api.call("GET", p + "/endpoints")[0]["id"],
            suite_revision_id=data["suite_revision_id"],
        ),
    )["id"]
    previous = None
    for kind, scenario, expected in [
        ("release", "unchanged", "pass"),
        ("release", "paraphrase", "warn"),
        ("release", "missing", "block"),
        ("candidate", "wrong_value", "warn"),
        ("confirm", "wrong_value", "block"),
    ]:
        q = dict(
            baseline_id=base,
            candidate_id=run(kind, scenario),
            graph_id=graph,
            discovery_id=previous if kind == "confirm" else None,
        )
        report = api.call("POST", path, 201, json=q)
        previous = report["id"]
        print(previous, report["result"]["decision"])
        assert report["result"]["decision"]["outcome"] == expected
        assert (
            report
            == api.call("POST", path, 201, json=q)
            == api.call("GET", path + "/" + previous)
        )
        if kind == "confirm":
            assert report["result"]["confirmed"]
    cancelled = api.call("POST", p + "/runs", 202, json=dict(data, kind="candidate"))["id"]
    api.call("POST", p + "/runs/" + cancelled + "/cancel", json={})
    result = api.call("POST", path, 201, json=dict(baseline_id=base, candidate_id=cancelled))
    assert result["result"]["decision"]["outcome"] == "inconclusive"
    from concurrent.futures import ThreadPoolExecutor
    from datetime import UTC, datetime, timedelta

    from flightrec.evidence import verify
    from flightrec.operations import tick

    cases = api.call("GET", p + "/incidents")
    case = next(x for x in cases if x["state"] == "confirmed")
    assert case["impact"]["workflows"] == ["Invoice processing"]
    url = p + "/incidents/" + case["id"]
    viewer = api.grant(p, "viewer")["token"]
    api.call("POST", url + "/export", 403, key=viewer, json={})
    api.call("POST", url + "/events", json=dict(action="acknowledge", reason="reviewed"))
    assert api.call("GET", url)["state"] == "acknowledged"
    with ThreadPoolExecutor(2) as pool:
        bundles = list(pool.map(lambda _: api.call("POST", url + "/export", json={}), range(2)))
    heads = [verify(x, replay=True)["head"] for x in bundles]
    assert heads[0] != heads[1] and api.call("GET", p + "/ledger/head")["head"] in heads
    with pytest.raises(ValueError):
        verify(bundles[0], heads[1])
    item = api.call("GET", path + "/" + case["comparison_id"])["candidate"]["run"]
    api.call("DELETE", p + "/runs/" + item + "/samples", 403, key=viewer)
    api.call("DELETE", p + "/runs/" + item + "/samples", 204)
    api.call("GET", p + "/runs/" + item + "/samples", 404)
    api.call("DELETE", p + "/runs/" + item + "/samples", 204)
    api.call("POST", p + "/retention/sweep", 403, key=viewer, json={})
    assert api.call("POST", p + "/retention/sweep", json={})["processed"] == 0
    with committed.begin() as conn:
        counts = conn.execute(
            sa.text("""
            SELECT count(*) FROM observations o
            JOIN feature_results f ON o.id=f.observation_id
            JOIN contract_results c ON o.id=c.observation_id
            WHERE o.run_id=:key AND o.payload='{}' AND f.payload='{}' AND c.payload='{}'
        """),
            dict(key=item),
        ).scalar_one()
        assert counts > 0
        assert (
            conn.scalar(
                sa.text("""
            SELECT payload->'candidate'->'probes'->'invoice'->'values'
            FROM comparisons WHERE id=:key
        """),
                dict(key=case["comparison_id"]),
            )
            == {}
        )
        with pytest.raises(sa.exc.DBAPIError), conn.begin_nested():
            conn.execute(
                sa.text(
                    "UPDATE observations SET payload='{\"restored\": true}' WHERE run_id=:key"
                ),
                dict(key=item),
            )
    assert (
        verify(api.call("POST", url + "/export", json={}), replay=True)["replay"]
        == "unavailable"
    )
    settings = dict(
        baseline_id=base,
        minutes=10,
        expires_at=(datetime.now(UTC) + timedelta(minutes=45)).isoformat(),
        call_cap=31,
        token_cap=100000,
    )
    schedule = api.call("POST", p + "/schedules", 201, json=settings)
    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(lambda _: tick(committed, "dev"), range(2))) == 1
    assert tick(committed, "dev") == 0
    assert api.call("GET", p + "/metrics")["runs"]["queued"] == 1
    target = p + "/schedules/" + schedule["id"]
    api.call("DELETE", target, 403, key=viewer)
    api.call("DELETE", target, 204)
    lease = claim(committed)
    assert lease and not step(committed, lease)
    stopped = api.call("GET", p + "/runs/" + str(lease.run))
    assert stopped["progress"]["reason"] == "schedule_expired"


def test_retention_clock(committed: sa.Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    from datetime import timedelta

    from flightrec import operations
    from flightrec.runner.worker import claim, step

    api, project, data = execution(committed, 1)
    item = api.call("POST", project + "/runs", 202, json=data)["id"]
    lease = claim(committed)
    assert lease
    while step(committed, lease):
        pass
    with committed.begin() as db:
        created = db.scalar(sa.text("SELECT created_at FROM runs WHERE id=:id"), {"id": item})
    assert created
    deadline = created + timedelta(days=30)
    samples = project + "/runs/" + item + "/samples"
    sweep = project + "/retention/sweep"
    monkeypatch.setattr(operations, "clock", lambda _: deadline - timedelta(microseconds=1))
    assert len(api.call("GET", samples)) == 1
    assert api.call("POST", sweep, json={})["processed"] == 0
    monkeypatch.setattr(operations, "clock", lambda _: deadline)
    api.call("GET", samples, 404)
    assert api.call("POST", sweep, json={})["processed"] == 1
    assert api.call("POST", sweep, json={})["processed"] == 0
    with committed.begin() as db:
        assert (
            db.scalar(
                sa.text("SELECT payload FROM observations WHERE run_id=:id"), {"id": item}
            )
            == {}
        )
