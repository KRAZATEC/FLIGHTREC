"""Network-free checks of configuration and schema boundaries."""

import json
from pathlib import Path

import pytest
import sqlalchemy as sa

from flightrec.api import application
from flightrec.api.boundary import safe
from flightrec.db.config import database, profile
from flightrec.db.repository import fingerprint


@pytest.mark.parametrize(
    "setting",
    [
        "DEMO_AUTH",
        "EXTERNAL_PROVIDERS",
        "EXTERNAL_SCHEDULER",
        "STORE_RAW",
        "DEV_PASSWORD",
        "AUTH_DISABLED",
        "PROVIDER_KEY",
    ],
)
def test_production_fails_closed(setting: str) -> None:
    with pytest.raises(ValueError):
        profile({"FLIGHTREC_PROFILE": "production", "FLIGHTREC_" + setting: "true"})


@pytest.mark.parametrize(
    "url",
    [
        "",
        "sqlite://",
        "postgresql+psycopg://a:b@localhost/flightrec_dev",
        "postgresql+psycopg://a:b@localhost/main?sslmode=verify-full",
    ],
)
def test_no_weak_database(monkeypatch: pytest.MonkeyPatch, url: str) -> None:
    monkeypatch.setenv("FLIGHTREC_PROFILE", "production")
    monkeypatch.setenv("FLIGHTREC_DATABASE_URL", url)
    with pytest.raises(ValueError):
        database()


@pytest.mark.parametrize("mode", ["dev", "production"])
def test_no_db_query_override(monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    monkeypatch.setenv("FLIGHTREC_PROFILE", mode)
    db = "flightrec_dev" if mode == "dev" else "main"
    query = "host=other.invalid" + ("&sslmode=verify-full" if mode == "production" else "")
    url = f"postgresql+psycopg://app:{'x' * 32}@localhost/{db}?{query}"
    monkeypatch.setenv("FLIGHTREC_DATABASE_URL", url)
    with pytest.raises(ValueError):
        database()


def test_origin_requires_local_profile_and_single_value() -> None:
    from flightrec.api.boundary import allowed_origin

    origin = "http://localhost:5173"
    assert allowed_origin("dev", [origin])
    assert allowed_origin("demo", [origin])
    assert not allowed_origin("production", [origin])
    assert not allowed_origin("dev", [origin, origin])
    assert allowed_origin("production", [])


def test_digest_input_order() -> None:
    assert fingerprint({"a": 1, "b": 2}) == fingerprint({"b": 2, "a": 1})
    with pytest.raises(ValueError):
        fingerprint({"x": float("nan")})


def test_secret_keys() -> None:
    assert not safe([{"body": {"api_Key": "synthetic"}}])
    assert not safe({"name": "Bearer fake"})


def test_openapi_contract() -> None:
    engine = sa.create_engine("postgresql+psycopg://")
    schema = application(engine, "dev").openapi()
    saved = Path(__file__).resolve().parents[3] / "docs/api/openapi.json"
    assert schema == json.loads(saved.read_bytes())
    for path, methods in schema["paths"].items():
        if path.startswith("/api/v1"):
            for method in methods.values():
                assert method["security"] == [{"HTTPBearer": []}]
                assert method["responses"]["422"]["content"]["application/json"]["schema"][
                    "$ref"
                ].endswith("/Error")
    assert "/api/v1/projects/{project_id}/runs" in schema["paths"]
    assert any("/comparisons" in path for path in schema["paths"])
    engine.dispose()
