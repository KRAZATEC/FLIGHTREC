"""Token never goes on the command line. Output is always JSON."""

import argparse
import json
import os
import re
import sys
import time
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from uuid import UUID

from flightrec.runner import Start, Status


def request(path: str, body: str | None, timeout: float, port: int) -> Status:
    token = os.environ.get("FR_API_TOKEN", "")
    if not re.fullmatch(r"fr_[a-zA-Z0-9_-]{43}", token):
        raise ValueError("invalid credentials")
    conn = HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        conn.request(
            "GET" if body is None else "POST",
            path,
            body,
            {"Authorization": "Bearer " + token, "Content-Type": "application/json"},
        )
        response = conn.getresponse()
        if response.status not in (200, 202):
            raise ValueError("request failed")
        return Status.model_validate_json(response.read(65536))
    finally:
        conn.close()


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] != "run":
        from flightrec.cli.commands import commands

        return commands()
    parser = argparse.ArgumentParser()
    parser.add_argument("group", choices=["run"])
    parser.add_argument("command", choices=["start", "status", "wait", "cancel"])
    parser.add_argument("project", type=UUID)
    parser.add_argument("target", help="request JSON file for start, otherwise run UUID")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    path = f"/api/v1/projects/{args.project}/runs"
    try:
        if not 1 <= args.timeout <= 3600 or not 1 <= args.port <= 65535:
            raise ValueError("timeout")
        body = None
        if args.command == "start":
            with Path(args.target).open("rb") as stream:
                content = stream.read(8193)
            if len(content) > 8192:
                raise ValueError("oversize")
            body = Start.model_validate_json(content).model_dump_json()
        else:
            path += "/" + str(UUID(args.target))
            if args.command == "cancel":
                path += "/cancel"
                body = "{}"
        deadline = time.monotonic() + args.timeout
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError
            result = request(path, body, min(10, left), args.port)
            if args.command != "wait" or result.state not in ("queued", "running"):
                print(result.model_dump_json())
                return 4 if args.command == "wait" and result.state != "completed" else 0
            time.sleep(min(1, left))
    except (OSError, HTTPException, ValueError):
        print(json.dumps({"error": "request_failed_or_timed_out"}), file=sys.stderr)
        return 4


if __name__ == "__main__":
    sys.exit(main())
