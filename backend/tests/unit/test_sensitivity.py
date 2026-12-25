from pathlib import Path

import pytest

from flightrec.benchmark import predict, trajectory
from flightrec.benchmark.study import inspect_case
from flightrec.domain import SensitivitySuite, Window
from flightrec.probes import load, parse
from flightrec.simulator import Simulator
from flightrec.statistics import compare
from flightrec.statistics.kernels import fisher, measure
from flightrec.statistics.monitoring import clean_power, diagnose, evidence, matches

PATH = Path(__file__).resolve().parents[3] / "examples/suites/dev.yaml"
SMALL = load(PATH)
LARGE = SensitivitySuite(repetitions=300, probes=SMALL.probes)


def test_power_and_weak_effect() -> None:
    assert fisher(0, 60, 3, 60) == pytest.approx(0.24369747899)
    assert clean_power(240)[1] < 0.9
    k, p = clean_power(300)
    assert k == 10 and p == pytest.approx(0.98419490847)
    with pytest.raises(ValueError):
        clean_power(0)
    signal = measure(
        "p/contract/0/expected", [True] * 60, [i >= 3 for i in range(60)], sensitive=True
    )
    assert signal.practical and signal.p is not None and signal.p > 0.05
    assert measure("p/parse", [True] * 60, [False] * 60, sensitive=True).threshold == 0.10


def test_bounded_development_plan() -> None:
    with pytest.raises(ValueError):
        parse(
            PATH.read_bytes().replace(b"repetitions: 60", b"repetitions: 300"), yaml_input=True
        )
    with pytest.raises(ValueError):
        SensitivitySuite(repetitions=301, probes=SMALL.probes)
    with pytest.raises(ValueError):
        trajectory(LARGE, 1000, "wrong_tool", 5)
    with pytest.raises(ValueError):
        trajectory(LARGE, 320, "wrong_tool", 2, noisy=True)


def test_matched_draws_and_compatibility() -> None:
    source = Simulator(scenario="wrong_label", seed=19, window=1, percent=5)
    little = source.run(SMALL, "unit")
    large = source.run(LARGE, "unit")
    assert tuple(s for s in large.samples if s.index < 60) == little.samples
    base = Simulator(scenario="baseline", seed=19, window=0, percent=0).run(LARGE, "unit")
    assert compare(base, little).decision.outcome == "inconclusive"
    assert Window.model_validate_json(large.model_dump_json()) == large
    assert Window.model_validate_json(little.model_dump_json()) == little
    assert compare(base, large).kernel == "sensitivity-v1"
    with pytest.raises(ValueError):
        Window(plan=little.plan, samples=large.samples)


@pytest.mark.parametrize(
    ("size", "failures", "advisory", "statistical"),
    [
        (60, 1, False, False),
        (60, 2, True, False),
        (60, 3, True, False),
        (300, 8, True, False),
        (300, 15, True, True),
    ],
)
def test_observed_failures_and_inference(
    size: int, failures: int, advisory: bool, statistical: bool
) -> None:
    suite = LARGE if size == 300 else SMALL
    base = Simulator(scenario="baseline", seed=1, window=0, percent=0).run(suite, "test")
    sample = Simulator(scenario="unchanged", seed=1, window=1, percent=0).run(suite, "test")
    rows = tuple(
        s.model_copy(update={"text": "billing"})
        if s.probe == "classifier" and s.index < failures
        else s
        for s in sample.samples
    )
    w = compare(base, Window(plan=sample.plan, samples=rows), strict=False)
    assert w.counts[-1].failed_slots == failures
    assert len(w.family) == 22
    values = evidence(w, 0.03)
    assert bool(values.review) == advisory
    assert bool(values.corrected) == statistical
    assert bool(dict(w.alerts)["full"]) == statistical
    assert w.decision.outcome != "block"


def test_study_replay_and_bounds() -> None:
    oracle = PATH.parents[2] / "benchmark/scenarios/dev-oracle.json"
    report = inspect_case(SMALL, oracle, 50)
    for kernel in ("kernel-v1", "sensitivity-v1"):
        side = report[kernel]
        assert len(set(side["digests"])) == 4
        assert len(side["evidence"]) == 4
        assert side["release"]["kernel"] == kernel
    for invalid in (-1, 520, 10000):
        with pytest.raises(ValueError):
            inspect_case(SMALL, oracle, invalid)


def test_disjoint_pairs_and_abstention() -> None:
    assert matches([("a",), ("b",), ("b",), ("c",)]) == ()
    assert matches([("a",), ("a",), ("c",), ("c",)]) == (2, 4)
    with pytest.raises(ValueError):
        matches([("a",)])
    _, _, windows, release = trajectory(LARGE, 300, "sparse", 100)
    assert not any(diagnose(windows).values())
    with pytest.raises(ValueError):
        diagnose([windows[0]] * 4)
    with pytest.raises(ValueError):
        diagnose([release, *windows[1:]])


def test_noisy_and_confirmed_channels() -> None:
    _, _, windows, release = trajectory(LARGE, 420, "wrong_label", 7, noisy=True)
    assert windows[0].counts[2].failed_slots > 0
    assert diagnose(windows)["review"] == 0
    assert diagnose(windows)["three_points"] == predict(windows, release)["full"]
    _, _, windows, release = trajectory(LARGE, 100, "wrong_tool", 100)
    assert diagnose(windows)["three_points"] == predict(windows, release)["full"] == 2
    assert release.decision.outcome == "block"
