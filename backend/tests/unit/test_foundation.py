import socket
import tomllib
from pathlib import Path

import pytest
from pytest_socket import SocketBlockedError

import flightrec
from flightrec.__main__ import main

BACKEND = Path(__file__).resolve().parents[2]


def test_installed_version_matches_source() -> None:
    project = tomllib.loads((BACKEND / "pyproject.toml").read_text(encoding="utf-8"))
    assert flightrec.__version__ == project["project"]["version"]


def test_no_configuration_required(capsys: pytest.CaptureFixture[str]) -> None:
    assert main({}) == 0
    assert "external providers, scheduling and raw storage off" in capsys.readouterr().out


def test_example_is_exactly_the_safe_profile() -> None:
    lines = (BACKEND.parent / ".env.example").read_text(encoding="utf-8").splitlines()
    assert lines == [
        "FLIGHTREC_PROFILE=dev",
        "FLIGHTREC_EXTERNAL_PROVIDERS=false",
        "FLIGHTREC_EXTERNAL_SCHEDULER=false",
        "FLIGHTREC_STORE_RAW=false",
    ]
    assert main(dict(line.split("=", 1) for line in lines)) == 0


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("PROFILE", "production"),
        ("EXTERNAL_PROVIDERS", "true"),
        ("EXTERNAL_SCHEDULER", "true"),
        ("STORE_RAW", "true"),
        ("STORE_RAW", ""),
        ("UNKNOWN_SENTINEL", "sensitive-sentinel"),
    ],
)
def test_reject_without_disclosure(
    key: str, value: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main({f"FLIGHTREC_{key}": value}) == 4
    captured = capsys.readouterr()
    assert not captured.out
    assert captured.err == "Unsupported FLIGHTREC setting for offline development\n"


def test_offline_guard_active() -> None:
    with (
        pytest.warns(UserWarning, match="tried to use socket"),
        pytest.raises(SocketBlockedError),
    ):
        with socket.socket():
            pytest.fail("socket guard disabled")
