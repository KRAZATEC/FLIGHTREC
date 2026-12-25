"""Local isolated E2E drill. Run from backend. Never uses application credentials."""

import os, sys, subprocess as sp, socket, uuid, secrets, json, time, threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import uvicorn, httpx
from flightrec.db.access import bootstrap
from flightrec.db.config import database
from flightrec.api import create_app
from flightrec.evidence import verify
from flightrec.runner.worker import claim, step

env = os.environ
for k in list(env):
    if k.upper().startswith(("FLIGHTREC_", "PG", "FR_")):
        del env[k]
pw = secrets.token_urlsafe(32)
compose = [
    "docker",
    "compose",
    "-p",
    "flightrec-drill-" + uuid.uuid4().hex,
    "-f",
    "../infra/compose.test.yaml",
]


def docker(*args, stdin=None):
    return sp.check_output(
        compose + list(args), input=stdin, env=dict(env, FLIGHTREC_TEST_PASSWORD=pw)
    )


def run(*args):
    return sp.check_output([sys.executable, "-Im", *args]).decode().strip()


out = Path("../benchmark/results")
out.mkdir(exist_ok=True, parents=True)
out = out.resolve()
prefix = ["exec", "-T", "postgres-test"]
stop = threading.Event()
vite = None


def worker():
    engine = database()
    while not stop.is_set():
        lease = claim(engine, "demo")
        if lease:
            while not stop.is_set() and step(engine, lease):
                pass
        else:
            stop.wait(0.3)
    engine.dispose()


try:
    docker("up", "-d", "--wait", "--wait-timeout", "120")
    addr = docker("port", "postgres-test", "5432").decode().strip()
    assert addr.startswith("127.0.0.1:")
    docker(*prefix, "createdb", "-U", "test_owner", "flightrec_demo")
    env["FLIGHTREC_PROFILE"] = "demo"
    env["FLIGHTREC_DATABASE_URL"] = (
        f"postgresql+psycopg://test_owner:{pw}@{addr}/flightrec_demo"
    )
    print(
        run("alembic", "upgrade", "head"),
        run("alembic", "current"),
        run("alembic", "check"),
        flush=True,
    )
    with database().begin() as db:
        key = bootstrap(db, "demo")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(
            uvicorn.Config(
                create_app(), log_level="error", access_log=False, proxy_headers=False
            )
        )
        th = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        th.start()
        for _ in range(200):
            if server.started:
                break
            time.sleep(0.1)
        assert server.started
        wt = threading.Thread(target=worker, daemon=True)
        wt.start()
        url = f"http://127.0.0.1:{port}/api/v1/projects"

        def cli(*args, code=0):
            r = sp.run(
                [
                    sys.executable,
                    "-Im",
                    "flightrec.cli",
                    *args,
                    "--port",
                    str(port),
                    "--timeout",
                    "1200",
                ],
                env=dict(env, FR_API_TOKEN=key),
                stdout=sp.PIPE,
            )
            if r.returncode != code:
                raise RuntimeError("CLI failed " + args[0] + " " + str(r.returncode))
            return json.loads(r.stdout)

        bundle = out / ("demo-" + uuid.uuid4().hex[:8] + ".zip")
        demo = cli("demo", str(bundle))
        print(bundle.name, demo, flush=True)
        assert demo["gates"] == dict(unchanged="pass", paraphrase="warn", mixed="block")
        print(
            cli("verify", str(bundle), "--head", demo["bundle"]["head"]),
            cli("replay", str(bundle)),
            flush=True,
        )
        url += "/" + demo["project"]
        with httpx.Client(
            timeout=60, trust_env=False, headers={"Authorization": "Bearer " + key}
        ) as h:

            def get(path):
                return h.get(url + path).raise_for_status().json()

            graph = get("/graphs")[0]["id"]
            for r in get("/comparisons"):
                gate = cli(
                    "gate",
                    demo["project"],
                    demo["baseline"],
                    r["candidate_id"],
                    graph,
                    code={"block": 2, "warn": 5, "pass": 0}[r["outcome"]],
                )
                print(gate, flush=True)
            viewer = (
                h.post(url + "/tokens", json={"role": "viewer"})
                .raise_for_status()
                .json()["token"]
            )
            front = {k: v for k, v in env.items() if not k.startswith("FLIGHTREC_")}
            vite = sp.Popen(
                [
                    "node",
                    "node_modules/vite/bin/vite.js",
                    "--host",
                    "127.0.0.1",
                    "--strictPort",
                ],
                env=dict(front, FR_PORT=str(port)),
                cwd="../frontend",
                creationflags=getattr(sp, "CREATE_NO_WINDOW", 0),
            )
            for _ in range(100):
                time.sleep(0.25)
                if vite.poll() is not None:
                    raise RuntimeError("local dashboard port unavailable")
                try:
                    if httpx.get("http://127.0.0.1:5173/", trust_env=False).status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
            if vite.poll() is not None:
                raise RuntimeError("vite stopped")
            browser = sp.run(
                ["node", "node_modules/@playwright/test/cli.js", "test", "--reporter=line"],
                env=dict(front, FR_API_TOKEN=key, FR_VIEWER=viewer),
                cwd="../frontend",
            )
            print("browser", browser.returncode, flush=True)
            if browser.returncode == 0:
                print(verify((out / "browser.zip").read_bytes(), replay=True))
                anchored = out / (bundle.stem + "-anchored.zip")
                cli("incident", "export", demo["project"], demo["incident"], str(anchored))
                checkpoint = out / (bundle.stem + "-head.json")
                sp.run(
                    [
                        sys.executable,
                        "-Im",
                        "flightrec.cli",
                        "checkpoint",
                        demo["project"],
                        str(checkpoint),
                        "--port",
                        str(port),
                    ],
                    env=dict(env, FR_API_TOKEN=viewer),
                    check=True,
                )
                sp.run(
                    [
                        sys.executable,
                        "-Im",
                        "flightrec.cli",
                        "replay",
                        str(anchored),
                        "--checkpoint",
                        str(checkpoint),
                    ],
                    env=front,
                    check=True,
                )
            # Timed sample reads from 10 concurrent clients using a single thread-safe connection pool.
            latest = get("/runs")[0]["id"]

            scale = {}
            extra = []
            if "--scale" in sys.argv:
                import yaml
                import sqlalchemy as sa

                size_db = database()

                def size():
                    with size_db.connect() as db:
                        return db.scalar(sa.text("select pg_database_size(current_database())"))

                def post(path, **body):
                    return h.post(url + path, json=body).raise_for_status().json()

                scale["before_bytes"] = size()
                defs = yaml.safe_load(Path("../examples/suites/dev.yaml").read_bytes())
                suites = [
                    post(
                        "/suites",
                        name="Load " + probe["name"],
                        definition=dict(
                            defs,
                            repetitions=1,
                            probes=[
                                dict(
                                    probe,
                                    name=f"{probe['name']}-{i:03d}",
                                    prompt=f"Case {i:03d}. " + probe["prompt"],
                                    contracts=probe["contracts"][:1],
                                )
                                for i in range(100)
                            ],
                        ),
                    )["id"]
                    for probe in defs["probes"]
                ]
                endpoints = [
                    get("/endpoints/" + get("/endpoints")[0]["id"] + "/revisions")[0]["id"]
                ]
                endpoints.extend(
                    post(
                        "/endpoints", name=f"Local {i}", definition=dict(model=f"fixture-{i}")
                    )["id"]
                    for i in range(1, 10)
                )
                for _ in range(3):
                    thread = threading.Thread(target=worker, daemon=True)
                    thread.start()
                    extra.append(thread)
                then = time.monotonic()
                run_ids = []
                for suite in suites:
                    for endpoint in endpoints:
                        run_ids.append(
                            post(
                                "/runs",
                                kind="candidate",
                                suite_revision_id=suite,
                                endpoint_revision_id=endpoint,
                                idempotency_key=uuid.uuid4().hex,
                                call_cap=100,
                                token_cap=200000,
                            )["id"]
                        )
                while True:
                    states = get("/metrics")["runs"]
                    if not states.get("running") and not states.get("queued"):
                        break
                    if time.monotonic() - then > 2400:
                        raise TimeoutError("workload")
                    time.sleep(3)
                assert states["completed"] >= 36
                scale.update(
                    seconds=time.monotonic() - then,
                    after_bytes=size(),
                    endpoints=10,
                    suites=3,
                    slots=3000,
                    distinct_probes_per_suite=100,
                    workers=4,
                )
                with size_db.connect() as db:
                    n, unique, committed = db.execute(
                        sa.text(
                            "SELECT count(*), count(distinct (run_id,probe_revision_id,sample_index)), "
                            "count(distinct id) FROM observations WHERE run_id=ANY(CAST(:ids AS uuid[]))"
                        ),
                        dict(ids=run_ids),
                    ).one()
                    assert n == unique == committed == 3000
                    scale.update(unique_slots=unique, distinct_ids=committed)
                size_db.dispose()
                print(scale, flush=True)

            def measure(i):
                start = time.perf_counter()
                if scale:
                    page = get(
                        "/runs/"
                        + run_ids[(i // 4) % 30]
                        + "/samples?limit=25&offset="
                        + str(25 * (i % 4))
                    )
                    assert len(page) == 25
                else:
                    get("/runs/" + latest + "/samples?limit=25&offset=" + str(25 * (i % 6)))
                return (time.perf_counter() - start) * 1000

            with ThreadPoolExecutor(10) as pool:
                times = list(pool.map(measure, range(100)))
            info = dict(
                scale=scale,
                samples=get("/metrics")["done"],
                p95_ms=sorted(times)[94],
                requests=len(times),
                concurrency=10,
                head=get("/ledger/head")["head"],
            )
            print(info, flush=True)
        stop.set()
        wt.join(15)
        for thread in extra:
            thread.join(15)
        server.should_exit = True
        th.join(10)
    started = time.monotonic()
    dump = docker(
        *prefix,
        "pg_dump",
        "-U",
        "test_owner",
        "-Fc",
        "--no-owner",
        "--no-acl",
        "--exclude-table-data=public.tokens",
        "flightrec_demo",
    )
    info["backup_s"] = time.monotonic() - started
    started = time.monotonic()
    docker(*prefix, "createdb", "-U", "test_owner", "restore_demo")
    docker(
        *prefix,
        "pg_restore",
        "-U",
        "test_owner",
        "--no-owner",
        "-e",
        "-d",
        "restore_demo",
        stdin=dump,
    )
    info["restore_s"] = time.monotonic() - started
    import sqlalchemy as sa
    from flightrec.db.access import Scope
    from flightrec.db.repository import Store
    from flightrec.incidents import export

    restored = sa.create_engine(
        env["FLIGHTREC_DATABASE_URL"].replace("flightrec_demo", "restore_demo"),
        hide_parameters=True,
    )
    with restored.begin() as db:
        assert (
            db.scalar(sa.text("select digest from ledger order by seq desc limit 1"))
            == info["head"]
        )
        info["database_bytes"] = db.scalar(
            sa.text("select pg_database_size(current_database())")
        )
        scope = Scope(
            uuid.UUID(demo["project"]),
            db.scalar(sa.text("select id from principals where operator")),
            "admin",
        )
        info["restored"] = verify(
            export(Store(db, scope), uuid.UUID(demo["incident"])), replay=True
        )
    info.update(demo=demo, browser_exit=browser.returncode, bundle=bundle.name)
    print(info, flush=True)
    (out / "drill.json").write_text(json.dumps(info, indent=2))
    sys.exit(browser.returncode)
finally:
    stop.set()
    if vite is not None:
        vite.terminate()
        vite.wait(timeout=20)
    docker("down", "--timeout", "5")
