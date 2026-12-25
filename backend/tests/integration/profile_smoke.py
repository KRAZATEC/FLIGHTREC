"""Isolated TLS and authorization fixture. Only run inside compose.assurance.yaml."""

import asyncio
import os
import secrets
import ssl
import sys
import tempfile
from pathlib import Path

import httpx
import sqlalchemy as sa
import uvicorn
import yaml
from alembic import command
from alembic.config import Config
from psycopg import sql

from flightrec.api import application, ready
from flightrec.db.access import bootstrap
from flightrec.db.config import database
from flightrec.runner.worker import claim, step


async def exercise(engine: sa.Engine) -> None:
    with engine.begin() as conn:
        key = bootstrap(conn, "production")
        assert ready(conn, "production")
        assert conn.scalar(sa.text("SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()"))
        assert not conn.scalar(
            sa.text("SELECT rolsuper FROM pg_roles WHERE rolname=current_user")
        )
        assert not conn.scalar(sa.text("SELECT has_schema_privilege('public','CREATE')"))
    app = application(engine, "production")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="https://local.invalid"
    ) as client:
        path = "/api/v1/projects"
        assert (await client.get(path)).status_code == 401
        client.headers["Authorization"] = "Bearer " + key
        body = {"name": "Synthetic TLS"}
        assert (
            await client.post(path, json=body, headers={"Origin": "http://localhost:5173"})
        ).status_code == 403
        assert (await client.post(path, json=body)).status_code == 201
        with engine.begin() as conn:
            new = bootstrap(conn, "production", rotate=True)
        assert (await client.get(path)).status_code == 401
        client.headers["Authorization"] = "Bearer " + new
        assert (await client.get(path)).status_code == 200


async def proxy_test(engine: sa.Engine, cert: Path) -> None:
    with engine.begin() as conn:
        key = bootstrap(conn, "production", rotate=True)
    origin = "https://flightrec.invalid:8443"
    server = uvicorn.Server(
        uvicorn.Config(
            application(engine, "production"),
            host="127.0.0.1",
            port=8181,
            proxy_headers=False,
            access_log=False,
            log_level="error",
        )
    )
    task = asyncio.create_task(server.serve())
    try:
        async with asyncio.timeout(15):
            while not server.started:
                await asyncio.sleep(0.05)
        context = ssl.create_default_context(cafile=str(cert))
        async with httpx.AsyncClient(
            base_url=origin, verify=context, trust_env=False, timeout=30
        ) as client:
            path = "/api/v1/projects"
            assert (await client.get("/health/ready")).status_code == 404
            response = await client.get(path)
            assert (
                response.status_code == 401 and "strict-transport-security" in response.headers
            )
            client.headers["Authorization"] = "Bearer " + key
            for bad in ("null", origin + ".invalid", "http://localhost:5173"):
                assert (
                    await client.post(path, json={}, headers={"Origin": bad})
                ).status_code == 403
            client.headers["Origin"] = origin
            response = await client.post(path, json={"name": "TLS recovery"})
            assert response.status_code == 201
            path += "/" + response.json()["id"]

            async def create(route: str, body: dict[str, object]) -> str:
                result = await client.post(path + route, json=body)
                assert result.status_code in (201, 202), result.status_code
                return str(result.json()["id"])

            endpoint = await create(
                "/endpoints", dict(name="local", definition=dict(model="synthetic"))
            )
            suite = yaml.safe_load(Path("../examples/suites/dev.yaml").read_bytes())
            spec = dict(suite, repetitions=1, probes=suite["probes"][:1])
            revision = await create("/suites", dict(name="fixture", definition=spec))
            run = await create(
                "/runs",
                dict(
                    kind="baseline",
                    endpoint_revision_id=endpoint,
                    suite_revision_id=revision,
                    idempotency_key="retention-test",
                    call_cap=1,
                    token_cap=5000,
                ),
            )
            lease = claim(engine, "production")
            assert lease
            while step(engine, lease):
                pass
            samples = path + "/runs/" + run + "/samples"
            assert len((await client.get(samples)).json()) == 1
            assert (await client.delete(samples)).status_code == 204
            assert (await client.get(samples)).status_code == 404
            assert (await client.post(path + "/retention/sweep", json={})).json() == {
                "processed": 0
            }
        print("Nginx TLS, browser origin and authenticated retention checks passed")
    finally:
        server.should_exit = True
        await task


def main() -> None:
    assert Path("/proc/self").resolve().stat().st_uid != 0
    assert not any(
        line.split()[1] == "00000000"
        for line in Path("/proc/net/route").read_text().splitlines()[1:]
    )
    with tempfile.NamedTemporaryFile(delete=False) as temp:
        temp.write(sys.stdin.buffer.read(8192))
    cert = Path(temp.name)
    os.environ.update(FLIGHTREC_PROFILE="production", PGSSLROOTCERT=str(cert))
    admin = sa.create_engine(
        sa.URL.create(
            "postgresql+psycopg",
            username="fixture_owner",
            password=os.environ.pop("FR_FIXTURE_PASSWORD"),
            host="database",
            database="assurance",
            query={"sslmode": "verify-full"},
        ),
        hide_parameters=True,
    )
    password = secrets.token_hex(32)
    with admin.begin() as conn:
        cfg = Config("alembic.ini")
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
        statement = sql.SQL("CREATE ROLE runtime LOGIN PASSWORD {}").format(
            sql.Literal(password)
        )
        conn.exec_driver_sql(statement.as_string())
        conn.exec_driver_sql("GRANT USAGE ON SCHEMA public TO runtime")
        conn.exec_driver_sql(
            "GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO runtime"
        )
        conn.exec_driver_sql("GRANT DELETE ON baseline_heads TO runtime")
    admin.dispose()
    url = f"postgresql+psycopg://runtime:{password}@database/assurance?sslmode=verify-full"
    os.environ["FLIGHTREC_DATABASE_URL"] = url.replace("@database", "@wrongname")
    invalid = database()
    try:
        with invalid.connect():
            raise RuntimeError("accepted mismatched certificate")
    except sa.exc.OperationalError as exc:
        assert "does not match" in str(exc)
    finally:
        invalid.dispose()
    os.environ["FLIGHTREC_DATABASE_URL"] = url
    engine = database()
    asyncio.run(exercise(engine))
    asyncio.run(proxy_test(engine, cert))
    engine.dispose()
    print(
        "TLS verified, wrong hostname rejected, no IPv4 default route, Origin and rotation OK"
    )


if __name__ == "__main__":
    main()
