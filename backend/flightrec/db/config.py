"""PostgreSQL connection policy shared by the API and migrations."""

import os
from collections.abc import Mapping
from typing import Literal

from sqlalchemy import Engine, create_engine, make_url
from sqlalchemy.exc import ArgumentError

HEAD = "0005"
type Profile = Literal["dev", "demo", "production"]


def profile(env: Mapping[str, str]) -> Profile:
    mode = env.get("FLIGHTREC_PROFILE", "dev")
    allowed = {"FLIGHTREC_PROFILE", "FLIGHTREC_DATABASE_URL", "FLIGHTREC_DEV_PASSWORD"}
    for flag in ("EXTERNAL_PROVIDERS", "EXTERNAL_SCHEDULER", "STORE_RAW"):
        key = "FLIGHTREC_" + flag
        allowed.add(key)
        if env.get(key, "false") != "false":
            raise ValueError("external access and raw storage disabled")
    if any(k.upper().startswith("FLIGHTREC_") and k not in allowed for k in env):
        raise ValueError("unsupported setting")
    if mode == "production" and "FLIGHTREC_DEV_PASSWORD" not in env:
        return "production"
    if mode == "dev":
        return "dev"
    if mode == "demo":
        return "demo"
    raise ValueError("invalid profile")


def database() -> Engine:
    mode = profile(os.environ)
    try:
        url = make_url(os.environ.get("FLIGHTREC_DATABASE_URL", ""))
    except (ArgumentError, ValueError):
        raise ValueError("invalid database configuration") from None
    if (
        url.drivername != "postgresql+psycopg"
        or not url.database
        or not url.username
        or not url.host
        or set(url.query) - ({"sslmode"} if mode == "production" else set())
    ):
        raise ValueError("explicit psycopg PostgreSQL URL required")
    if mode == "production":
        if (
            url.query.get("sslmode") != "verify-full"
            or len(url.password or "") < 24
            or url.username == "postgres"
            or url.database in ("flightrec_dev", "flightrec_test", "flightrec_demo")
        ):
            raise ValueError("production requires a dedicated TLS database")
    elif url.database != "flightrec_" + mode or url.host not in (
        "127.0.0.1",
        "localhost",
        "postgres",
    ):
        raise ValueError("local profile requires its own database")
    return create_engine(
        url,
        hide_parameters=True,
        pool_pre_ping=True,
        connect_args={
            "connect_timeout": 5,
            "options": "-c timezone=UTC -c statement_timeout=10000 -c lock_timeout=4000",
        },
    )
