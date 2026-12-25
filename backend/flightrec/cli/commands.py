"""Authenticated loopback operations and network-independent archive tools."""

import argparse
import json
import os
import re
import sys
import time
from http.client import HTTPConnection
from pathlib import Path
from uuid import UUID, uuid4

from flightrec.db.repository import Body
from flightrec.evidence import LIMIT, Checkpoint, decode, encode, verify
from flightrec.probes import load

CODES = {"pass": 0, "block": 2, "inconclusive": 3, "warn": 5}


def commands() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action",
        choices=[
            "demo",
            "suite",
            "endpoint",
            "baseline",
            "compare",
            "gate",
            "incident",
            "checkpoint",
            "verify",
            "replay",
        ],
    )
    parser.add_argument("args", nargs="*")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--head")
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        items = args.args
        cmd = args.action
        checkpoint = None
        if args.head is not None or args.checkpoint is not None:
            if cmd not in ("verify", "replay"):
                raise ValueError
        if args.checkpoint is not None:
            with args.checkpoint.open("rb") as stream:
                data = stream.read(513)
            if len(data) > 512:
                raise ValueError
            decode(data)
            checkpoint = Checkpoint.model_validate_json(data)
        if cmd in ("verify", "replay"):
            with Path(items[0]).open("rb") as f:
                result = verify(
                    f.read(LIMIT + 1), args.head, cmd == "replay", checkpoint=checkpoint
                )
            print(json.dumps(result))
            return 3 if result.get("replay") == "unavailable" else 0
        if cmd == "suite" and items[0] == "validate":
            print(json.dumps(dict(digest=load(Path(items[1])).digest)))
            return 0
        if not 1 <= args.timeout <= 3600 or not 1 <= args.port <= 65535:
            raise ValueError
        token = os.environ.get("FR_API_TOKEN", "")
        if not re.fullmatch(r"fr_[a-zA-Z0-9_-]{43}", token):
            raise ValueError
        end = time.monotonic() + args.timeout
        root = "/api/v1/projects"

        def fetch(path: str, data: Body | None = None) -> bytes:
            left = end - time.monotonic()
            if left <= 0:
                raise TimeoutError
            conn = HTTPConnection("127.0.0.1", args.port, timeout=min(left, 30))
            try:
                conn.request(
                    "GET" if data is None else "POST",
                    root + path,
                    None if data is None else json.dumps(data),
                    {"Authorization": "Bearer " + token, "Content-Type": "application/json"},
                )
                r = conn.getresponse()
                if r.status not in (200, 201, 202):
                    raise ValueError
                raw = r.read(LIMIT + 1)
                if len(raw) > LIMIT:
                    raise ValueError
                return raw
            finally:
                conn.close()

        def call(path: str, data: Body | None = None) -> Body:
            result: Body = json.loads(fetch(path, data))
            return result

        def save(item: str, path: str) -> Body:
            raw = fetch("/incidents/" + str(UUID(item)) + "/export", {})
            info = verify(raw, replay=True)
            with Path(path).open("xb") as stream:
                stream.write(raw)
            return info

        code = 0
        if cmd == "demo":
            project = call("", dict(name="demo-" + uuid4().hex[:10]))["id"]
            root += "/" + project
            e = call(
                "/endpoints",
                dict(name="Simulator", definition=dict(model="synthetic", max_tokens=512)),
            )
            import yaml

            suite = call(
                "/suites",
                dict(
                    name="Workflows",
                    definition=yaml.safe_load(Path("../examples/suites/dev.yaml").read_bytes()),
                ),
            )
            graph = call(
                "/graphs/demo",
                dict(endpoint_id=e["resource_id"], suite_revision_id=suite["id"]),
            )

            def run(kind: str, scenario: str) -> str:
                r = call(
                    "/runs",
                    dict(
                        kind=kind,
                        scenario=scenario,
                        endpoint_revision_id=e["id"],
                        suite_revision_id=suite["id"],
                        idempotency_key=uuid4().hex,
                        call_cap=200,
                        token_cap=250000,
                    ),
                )
                while r["state"] in ("queued", "running"):
                    time.sleep(0.5)
                    r = call("/runs/" + r["id"])
                if r["state"] != "completed":
                    raise ValueError
                return str(r["id"])

            baseline = call("/baselines", dict(run_id=run("baseline", "baseline")))["id"]
            call("/baselines/" + baseline + "/approve", {})
            results = {}
            for scenario in ("unchanged", "paraphrase", "mixed"):
                candidate = run("release", scenario)
                comparison = call(
                    "/comparisons",
                    dict(baseline_id=baseline, candidate_id=candidate, graph_id=graph["id"]),
                )
                results[scenario] = comparison["result"]["decision"]["outcome"]
            cases = json.loads(fetch("/incidents"))
            item = next(c["id"] for c in cases if c["comparison_id"] == comparison["id"])
            result = dict(
                project=project,
                baseline=baseline,
                candidate=candidate,
                incident=item,
                gates=results,
                bundle=save(item, items[0]),
            )
        else:
            op = items.pop(0) if cmd in ("suite", "endpoint", "baseline", "incident") else ""
            root += "/" + str(UUID(items.pop(0)))
            if cmd == "checkpoint":
                if len(items) != 1:
                    raise ValueError
                current = Checkpoint(
                    project=UUID(root.rsplit("/", 1)[1]), **call("/ledger/head")
                )
                result = current.model_dump(mode="json")
                with Path(items[0]).open("xb") as stream:
                    stream.write(encode(result))
            elif cmd in ("compare", "gate"):
                q = dict(baseline_id=str(UUID(items[0])), candidate_id=str(UUID(items[1])))
                if len(items) > 2:
                    q["graph_id"] = str(UUID(items[2]))
                result = call("/gate" if cmd == "gate" else "/comparisons", q)
                if cmd == "gate":
                    code = CODES[result["decision"]["outcome"]]
            elif (cmd, op) == ("suite", "import"):
                import yaml

                load(Path(items[1]))
                result = call(
                    "/suites",
                    dict(name=items[0], definition=yaml.safe_load(Path(items[1]).read_bytes())),
                )
            elif (cmd, op) == ("endpoint", "add"):
                result = call(
                    "/endpoints",
                    dict(name=items[0], definition=dict(model="synthetic", max_tokens=512)),
                )
            elif (cmd, op) == ("baseline", "create"):
                result = call("/baselines", dict(run_id=str(UUID(items[0]))))
            elif (cmd, op) == ("baseline", "approve"):
                result = call("/baselines/" + str(UUID(items[0])) + "/approve", {})
            elif (cmd, op) == ("incident", "export"):
                result = save(items[0], items[1])
            else:
                raise ValueError
        print(json.dumps(result, allow_nan=False))
        return code
    except Exception:
        print('{"error":"invalid_or_unavailable"}', file=sys.stderr)
        return 4
