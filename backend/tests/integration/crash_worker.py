"""Subprocess of the disposable recovery test. Wait for forced termination."""

import json
import re
import sys

import sqlalchemy as sa

from flightrec.runner.worker import claim, reserve, step

if __name__ == "__main__":
    url, schema = json.loads(sys.stdin.readline(2048))
    target = sa.make_url(url)
    if (
        target.host != "127.0.0.1"
        or target.database != "flightrec_test"
        or not re.fullmatch("committed_[0-9a-f]{32}", schema)
    ):
        raise RuntimeError("invalid recovery fixture")
    engine = sa.create_engine(
        target, hide_parameters=True, connect_args={"options": "-c search_path=" + schema}
    )
    lease = claim(engine)
    if not lease or not step(engine, lease) or not reserve(engine, lease):
        raise RuntimeError("reservation failed")
    print("reserved", flush=True)
    sys.stdin.read(1)
