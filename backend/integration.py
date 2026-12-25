"""Start a unique local test database. Never consume the configured application URL."""

import os
import secrets
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parent


def main() -> int:
    name = "flightrec-test-" + uuid4().hex
    compose = [
        "docker",
        "compose",
        "-p",
        name,
        "-f",
        str(ROOT.parent / "infra/compose.test.yaml"),
    ]
    env = {
        k: v for k, v in os.environ.items() if not k.upper().startswith(("FLIGHTREC_", "PG"))
    }
    env["FLIGHTREC_TEST_PASSWORD"] = secrets.token_urlsafe(32)

    def docker(*args: str) -> str:
        return subprocess.check_output([*compose, *args], env=env, text=True).strip()  # noqa: S603

    try:
        docker("up", "-d", "--wait", "--wait-timeout", "90")
        host, port = docker("port", "postgres-test", "5432").rsplit(":", 1)
        if host != "127.0.0.1" or not port.isdecimal():
            raise RuntimeError("expected ephemeral loopback port")
        env["FLIGHTREC_TEST_PORT"] = port
        command = [sys.executable]
        if sys.argv[1:] == ["--container"]:
            container = docker("ps", "-q", "postgres-test")
            env["FLIGHTREC_TEST_PORT"] = "5432"
            command = [
                "docker",
                "run",
                "--rm",
                "--network",
                "container:" + container,
                "-e",
                "FLIGHTREC_TEST_PASSWORD",
                "-e",
                "FLIGHTREC_TEST_PORT",
                "flightrec-check",
                ".venv/bin/python",
            ]
        return subprocess.run(  # noqa: S603 - fixed test invocation
            [
                *command,
                "-Im",
                "pytest",
                "-p",
                "no:cacheprovider",
                "-o",
                "addopts=--strict-config --strict-markers --import-mode=importlib",
                "--allow-hosts=127.0.0.1",
                "tests/integration",
                "-q",
                "-s",
                "--tb=short",
            ],
            cwd=ROOT,
            env=env,
            check=False,
        ).returncode
    finally:
        docker("down", "--timeout", "5")


if __name__ == "__main__":
    sys.exit(main())
