"""Run the same offline checks locally and in CI from a synced environment."""

import subprocess
import sys
from pathlib import Path

if __name__ == "__main__":
    for args in (
        ("flightrec",),
        ("ruff", "check", "."),
        ("ruff", "format", "--check", "."),
        ("mypy", "flightrec", "tests", "check.py", "integration.py", "migrations"),
        ("pytest", "-q"),
    ):
        print("python -Im", *args, flush=True)
        result = subprocess.run(  # noqa: S603 - fixed modules, isolated interpreter
            [sys.executable, "-Im", *args], cwd=Path(__file__).parent, check=False
        )
        if result.returncode:
            sys.exit(result.returncode)
