import json
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
import yaml
from hypothesis import given, settings
from hypothesis import strategies as st

from flightrec.benchmark import demo, predict, schedule
from flightrec.benchmark.metrics import confusion, metrics
from flightrec.contracts import evaluate
from flightrec.domain import Contract, Observation, Suite, Window
from flightrec.features import extract
from flightrec.probes import load, parse, strict, validator
from flightrec.simulator import Scenario, Simulator
from flightrec.statistics import compare
from flightrec.statistics.kernels import fisher, holm, measure, newcombe, permutation, wilson

ROOT = Path(__file__).resolve().parents[3]
PATH = ROOT / "examples/suites/dev.yaml"
SUITE = load(PATH)


def run(
    scenario: Scenario, window: int = 1, percent: int = 100, suite: Suite = SUITE
) -> Window:
    return Simulator(scenario=scenario, seed=7, window=window, percent=percent).run(
        suite, "fixture"
    )


BASE = run("baseline", 0)


@pytest.mark.parametrize(
    "data",
    [
        '{"a":1,"a":2}',
        "NaN",
        "Infinity",
        "-Infinity",
        "1e999",
        "[[[[",
        '"\\ud800"',
        "[" * 20 + "]" * 20,
        "null true",
        "1" * 66000,
    ],
)
def test_strict(data: str) -> None:
    with pytest.raises(ValueError):
        strict(data)


@pytest.mark.parametrize(
    "bad",
    [
        "schema_version: 1\n",
        "a: &x [1]\nb: *x\n",
        "x: !!python/name:os.system ''\n",
        "x: .inf\n",
        "x: 1\nx: 2\n",
        "x: " + "a" * 65537,
    ],
)
def test_bad_yaml(bad: str) -> None:
    with pytest.raises(ValueError):
        parse(bad.encode() + PATH.read_bytes(), yaml_input=True)


@pytest.mark.parametrize(
    "mutation", ["ref", "count", "capability", "unknown", "bool", "regex", "duplicate", "code"]
)
def test_json(mutation: str) -> None:
    raw = yaml.safe_load(PATH.read_text())
    assert parse(json.dumps(raw).encode()) == SUITE
    p = raw["probes"][0]
    if mutation == "ref":
        p["contracts"][0]["definition"]["properties"]["note"] = {
            "$ref": "https://invalid.example"
        }
    elif mutation == "count":
        raw["repetitions"] = 121
    elif mutation == "capability":
        p["contracts"] = [dict(kind="tool", expected="run")]
    elif mutation == "unknown":
        p["endpoint"] = "invalid"
    elif mutation == "bool":
        raw["repetitions"] = True
    elif mutation == "regex":
        p["contracts"][0]["definition"]["pattern"] = ".*"
    elif mutation == "code":
        p["contracts"] = [dict(kind="script")]
    else:
        raw["probes"][1] = p
    with pytest.raises(ValueError):
        parse(json.dumps(raw).encode())


def test_date_and_strict_equality() -> None:
    assert not validator('{"type":"string","format":"date"}').is_valid("2026-02-30")
    sample = BASE.samples[0].model_copy(update={"text": '{"x":1}'})
    cases: list[tuple[int | str, str]] = [(1, "pass"), (True, "fail"), ("1", "fail")]
    for expected, status in cases:
        assert (
            evaluate(Contract(kind="equals", field="x", expected=expected), sample).status
            == status
        )
    assert evaluate(Contract(kind="max_length", expected=2), sample).status == "fail"
    assert evaluate(Contract(kind="forbidden", field="x"), sample).status == "fail"


def test_controls() -> None:
    with pytest.raises(ValueError):
        Window(plan=BASE.plan, samples=BASE.samples[:1] * 2)
    with pytest.raises(ValueError):
        Simulator(scenario="baseline", seed=10000, window=0, percent=0)
    with pytest.raises(ValueError):
        BASE.plan.approved = False
    with pytest.raises(ValueError):
        Observation.model_validate({**BASE.samples[0].model_dump(), "latency_ms": -1})
    for changes in (
        {"approved": False},
        {"independent": False},
        {"at": BASE.plan.at - timedelta(days=40)},
    ):
        base = BASE.model_copy(update={"plan": BASE.plan.model_copy(update=changes)})
        assert compare(base, run("unchanged")).decision.outcome == "inconclusive"


def test_revision_and_unsupported() -> None:
    candidate = run("unchanged")
    p, *rest = SUITE.probes
    for c in (
        Contract(kind="required", field="other"),
        Contract(kind="json_schema", definition='{"$ref":"x"}'),
    ):
        suite = Suite(repetitions=60, probes=(p.model_copy(update={"contracts": (c,)}), *rest))
        assert compare(BASE, run("unchanged", suite=suite)).kind == "incompatible"
        if c.definition:
            assert evaluate(c, candidate.samples[0]).status == "error"
            assert (
                compare(
                    run("baseline", 0, suite=suite), run("unchanged", suite=suite)
                ).decision.outcome
                == "inconclusive"
            )
    different = candidate.model_copy(
        update={"plan": candidate.plan.model_copy(update={"endpoint": "v2"})}
    )
    assert compare(BASE, different).kind == "incompatible"
    assert compare(BASE, different, release=True).decision.outcome == "pass"


@pytest.mark.parametrize(
    ("scenario", "outcome", "reason"),
    [
        ("unchanged", "pass", "complete"),
        ("paraphrase", "warn", "behavioural"),
        ("malformed", "block", "json_schema"),
        ("missing", "block", "critical"),
        ("wrong_value", "block", "equals"),
        ("wrong_tool", "block", "tool"),
        ("bad_args", "block", "arguments"),
        ("wrong_label", "block", "expected"),
        ("refusal", "block", "expected"),
        ("latency", "warn", "operational"),
        ("mixed", "block", "critical"),
        ("changed", "inconclusive", "incompatible"),
        ("sparse", "inconclusive", "insufficient_data"),
        ("usage", "pass", "complete"),
    ],
)
def test_scenarios(scenario: Scenario, outcome: str, reason: str) -> None:
    w = compare(BASE, run(scenario), release=True)
    assert w.decision.outcome == outcome
    assert reason in str(w.decision.reasons)
    if scenario == "usage":
        assert all(c.missing_usage == 60 for c in w.counts[3:])
    if scenario == "wrong_value":
        assert w.counts[3].failures == (("contract/2/equals", 60),)
    if scenario == "mixed":
        assert w.counts[3].failed_slots == w.counts[4].failed_slots == 60


@pytest.mark.parametrize(
    "status",
    [
        "transport_error",
        "rate_limited",
        "timeout",
        "provider_error",
        "invalid_response",
        "budget_exhausted",
        "cancelled",
    ],
)
def test_transport(status: str) -> None:
    candidate = run("unchanged")
    errors = tuple(
        Observation.model_validate(
            dict(status=status, probe="invoice", run_id=candidate.plan.id, index=i)
        )
        for i in range(12)
    )
    assert evaluate(SUITE.probes[0].contracts[0], errors[0]).status == "not_applicable"
    w = compare(BASE, Window(plan=candidate.plan, samples=errors + candidate.samples[12:]))
    assert w.counts[3].eligible == 48
    assert w.counts[3].excluded == ((status, 12),)
    assert w.family[0].rates == (1.0, 1.0)
    assert w.family[0].m == 48
    assert not w.counts[3].failures
    assert (
        compare(
            BASE, Window(plan=candidate.plan, samples=candidate.samples[13:])
        ).decision.outcome
        == "inconclusive"
    )


def test_truncation_and_critical() -> None:
    w = run("missing")
    truncated = w.samples[0].model_copy(update={"finish": "length"})
    assert not truncated.eligible
    few = Window(plan=w.plan, samples=w.samples[:1])
    assert compare(BASE, few).decision.hard
    assert compare(BASE, few, strict=False).decision.outcome == "inconclusive"
    assert not compare(BASE, run("malformed")).decision.hard
    assert not any(f.key.startswith("contract") for f in extract(SUITE.probes[0], truncated))


def test_interval_boundaries() -> None:
    for n in range(1, 121):
        assert wilson(0, n)[0] == 0 and wilson(n, n)[1] == 1
        assert newcombe(n, n, 0, n)[0] == -1
        assert newcombe(0, n, n, n)[1] == 1


def test_statistics() -> None:
    assert fisher(1, 10, 11, 14) == pytest.approx(0.0027594561852200836)
    assert wilson(0, 10) == pytest.approx((0, 0.27753279986))
    assert newcombe(0, 10, 10, 10) == pytest.approx((0.60750936, 1), abs=1e-5)
    assert holm([0.04, 0.01, 0.03, 0.002]) == pytest.approx([0.06, 0.03, 0.06, 0.008])
    assert holm([]) == []
    assert permutation((30, 0), (0, 30), ()) == (1.0, 0.0001)
    assert permutation((30, 0), (0, 30), (2,)) == (2.0, 0.0001)
    assert permutation((15, 15), (15, 15), ()) == (0.0, 1.0)
    values: list[int | str] = [True, 5, "only"]
    for value in values:
        signal = measure("p/length", [value] * 30, [value] * 30)
        assert signal.reason == "constant" and signal.p is None and signal.effect == 0
    assert measure("p/length", [1] * 29, [2] * 30).reason == "insufficient_data"
    weak = measure("p/contract", [True] * 30, [i < 27 for i in range(30)])
    assert weak.practical and weak.p is not None and weak.p > 0.05
    tiny = measure("p/length", [0] * 30, [1] * 30)
    assert tiny.p == 0.0001 and not tiny.practical
    assert not tiny.model_copy(update={"adjusted": tiny.p}).flagged
    assert not weak.model_copy(update={"adjusted": weak.p}).flagged


@given(st.lists(st.floats(min_value=0, max_value=1), max_size=30))
@settings(derandomize=True, database=None)
def test_holm_properties(values: list[float]) -> None:
    adjusted = holm(values)
    assert sorted(adjusted) == holm(sorted(values))
    assert all(p <= q <= 1 for p, q in zip(values, adjusted, strict=True))


def test_replay_and_oracle() -> None:
    first = run("wrong_label", percent=50)
    second = run("wrong_label", percent=50)
    assert first.model_dump_json() == second.model_dump_json()
    assert first.samples != run("wrong_label", 2, 50).samples
    assert compare(BASE, first).digest == compare(BASE, second).digest
    assert "scenario" not in first.model_dump_json()
    assert "seed" not in first.model_dump_json()
    assert len(schedule(ROOT / "benchmark/scenarios/dev-oracle.json")) == 320
    assert demo(SUITE) == demo(SUITE)
    family = compare(BASE, first).family
    assert all(
        s.adjusted is None if s.p is None else s.adjusted is not None and s.adjusted >= s.p
        for s in family
    )


def test_confirmation_and_metrics() -> None:
    windows = [compare(BASE, run("wrong_label", i)) for i in range(1, 5)]
    assert predict(windows, windows[0])["full"] == 2
    with pytest.raises(ValueError):
        predict([windows[0]] * 4, windows[0])
    windows[1] = compare(BASE, run("wrong_tool", 2))
    windows[3] = compare(BASE, run("wrong_tool", 4))
    assert predict(windows, windows[0])["full"] == 0
    rows: list[dict[str, Any]] = [
        dict(
            label=label,
            cell=label,
            **dict.fromkeys(
                ["full", "contract", "exact", "threshold", "corrected", "release"], v
            ),
        )
        for label, v in [("harmful", 2), ("harmful", 0), ("control", 0), ("benign", 2)]
    ]
    assert confusion(rows, "full") == dict(
        tp=1, fp=1, fn=1, tn=1, precision=0.5, recall=0.5, f1=0.5
    )
    assert metrics(rows)["full"]["unchanged"] == [0, 1]
