from datetime import UTC, datetime, timedelta
from math import comb
from pathlib import Path
from uuid import uuid4

import pytest

from flightrec.analysis import Policy, ProbeData, Window, evaluate
from flightrec.benchmark import predict, trajectory
from flightrec.domain import Suite
from flightrec.probes import load, parse
from flightrec.runner import Compatibility
from flightrec.statistics.kernels import fisher

SOURCE = Path(__file__).resolve().parents[3] / "examples/suites/dev.yaml"


@pytest.mark.parametrize("size", ["121", "300", "599", "600.0", "601"])
def test_only_explicit_budget(size: str) -> None:
    with pytest.raises(ValueError):
        parse(
            SOURCE.read_bytes().replace(b"repetitions: 60", b"repetitions: " + size.encode()),
            yaml_input=True,
        )


def test_indexed_probes_share_only_capabilities() -> None:
    import json

    import yaml

    raw = yaml.safe_load(SOURCE.read_bytes())
    source = raw["probes"][1]
    probes = [dict(source, name=f"support-{i:03d}") for i in range(100)]

    def validate(n: int) -> Suite:
        return parse(json.dumps(dict(raw, probes=probes, repetitions=n)).encode())

    suite = validate(1)
    assert all(p.family == "support" for p in suite.probes)
    assert len({p.digest for p in suite.probes}) == 100
    with pytest.raises(ValueError):
        validate(19)
    probes[0]["name"] = "invoice-000"
    with pytest.raises(ValueError):
        validate(1)
    probes[0]["name"] = "support-001"
    with pytest.raises(ValueError):
        validate(1)


def test_fisher_exact_recurrence() -> None:
    for n, m in ((5, 7), (10, 10), (13, 4)):
        for x in range(n + 1):
            for y in range(m + 1):
                k = x + y
                observed = comb(n, x) * comb(m, y)
                terms = [
                    comb(n, j) * comb(m, k - j) for j in range(max(0, k - m), min(n, k) + 1)
                ]
                assert fisher(x, n, y, m) == sum(w for w in terms if w <= observed) / comb(
                    n + m, k
                )


def test_v2_weak_regression_and_coverage() -> None:
    suite = Suite(probes=load(SOURCE).probes, repetitions=600)
    _, _, windows, release = trajectory(suite, 50, "missing", 5)
    assert predict(windows, release)["full"] == 2
    assert windows[0].kernel == "sensitivity-v2"
    assert release.decision.hard
    _, _, windows, _ = trajectory(suite, 50, "sparse", 100)
    assert all(w.decision.outcome == "inconclusive" for w in windows)


def test_persisted_policy_requires_coverage_and_confirmation() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)

    def sample(n: int, failed: int, offset: int) -> Window:
        when = start + timedelta(hours=offset)
        return Window(
            run=uuid4(),
            state="completed",
            start=when,
            end=when,
            probes={
                "classifier": ProbeData(
                    planned=600,
                    eligible=n,
                    values={"contract/0/expected": [i >= failed for i in range(n)]},
                )
            },
            controls="test",
            endpoint=uuid4(),
            suite=uuid4(),
            contracts={},
            charges=0,
            calls=n,
            unknown=0,
        )

    base = sample(600, 0, 0)
    compat = Compatibility(kind="same_config", reasons=[])
    first = evaluate(base, sample(600, 30, 1), compat, Policy(), 1, [])
    assert first.analysis == "sensitivity-v2" and first.decision.outcome == "warn"
    assert first.family[0].threshold == 0.03
    second = evaluate(base, sample(600, 28, 2), compat, Policy(), 2, first.harmful)
    assert second.confirmed and second.decision.outcome == "block"
    sparse = evaluate(base, sample(479, 40, 2), compat, Policy(), 2, first.harmful)
    assert not sparse.confirmed and sparse.decision.outcome == "inconclusive"
    tiny = evaluate(base, sample(600, 17, 2), compat, Policy(), 2, first.harmful)
    assert not tiny.confirmed
