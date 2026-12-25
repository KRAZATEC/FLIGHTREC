"""Offline development evaluation only. No holdout loader."""

import json
import platform
import sys
from collections import Counter
from importlib.metadata import version
from pathlib import Path
from typing import Literal

import numpy as np

from flightrec.benchmark.metrics import Row, confusion, metrics
from flightrec.domain import Record, Suite, Window, identity
from flightrec.probes import load, strict
from flightrec.simulator import Scenario, Simulator
from flightrec.statistics import Comparison, compare


class Cell(Record):
    scenario: Scenario
    label: Literal[
        "control", "benign", "harmful", "operational", "execution", "usage", "abstain"
    ]
    affected: tuple[str, ...]


class Oracle(Record):
    cells: tuple[Cell, ...]


def schedule(path: Path) -> list[tuple[Cell, int]]:
    with path.open("rb") as stream:
        data = strict(stream.read(65537).decode("utf8"))
    oracle = Oracle.model_validate_json(json.dumps(data))
    if (
        len({c.scenario for c in oracle.cells}) != 16
        or len(oracle.cells) != 16
        or "baseline" in {c.scenario for c in oracle.cells}
    ):
        raise ValueError("incomplete development schedule")
    return [
        (c, p)
        for c in oracle.cells
        for p in (
            (5, 20, 50) if c.label == "harmful" else (60,) if c.label == "execution" else (100,)
        )
        for _ in range(10)
    ]


def predict(windows: list[Comparison], release: Comparison) -> Row:
    if (
        len(windows) != 4
        or len({w.candidate for w in windows}) != 4
        or len({w.baseline for w in windows}) != 1
    ):
        raise ValueError("expected four disjoint windows and one pinned baseline")
    alerts = [dict(w.alerts) for w in windows]
    out: Row = {
        "release": int(release.decision.outcome == "block"),
        "gate": release.decision.outcome,
        "hard": bool(release.decision.hard),
        "covered": all(w.decision.outcome != "inconclusive" for w in windows),
    }
    for method in alerts[0]:
        matches = [
            i + 2 for i in (0, 2) if set(alerts[i][method]).intersection(alerts[i + 1][method])
        ]
        out[method] = min(matches, default=0)
        out[method + "_count"] = len(matches)
    return out


def trajectory(
    suite: Suite, seed: int, scenario: Scenario, percent: int, *, noisy: bool = False
) -> tuple[Window, list[Window], list[Comparison], Comparison]:
    unit = str(identity(f"development/{seed}"))
    if noisy:
        if scenario != "wrong_label" or percent not in (2, 7):
            raise ValueError("invalid noisy control")
        raw = Simulator(scenario="wrong_label", seed=seed, window=0, percent=2).run(suite, unit)
        base = Window(plan=raw.plan.model_copy(update={"approved": True}), samples=raw.samples)
    else:
        base = Simulator(scenario="baseline", seed=seed, window=0, percent=0).run(suite, unit)
    candidates = [
        Simulator(scenario=scenario, seed=seed, window=w, percent=percent).run(suite, unit)
        for w in range(1, 5)
    ]
    windows = [compare(base, c, strict=False) for c in candidates]
    release = compare(base, candidates[0], release=True)
    return base, candidates, windows, release


def run(suite: Suite, oracle: Path) -> Row:
    jobs = schedule(oracle)
    if suite.repetitions != 60 or tuple(p.name for p in suite.probes) != (
        "invoice",
        "support",
        "classifier",
    ):
        raise ValueError("protocol requires three development probes and 60 slots")
    predictions: dict[int, Row] = {}
    calls = tokens = missing = 0
    for index in np.random.Generator(np.random.PCG64(419)).permutation(len(jobs)):
        seed = int(index)
        cell, percent = jobs[seed]
        unit = str(identity(f"development/{seed}"))
        base, candidates, windows, release = trajectory(suite, seed, cell.scenario, percent)
        predictions[seed] = predict(windows, release)
        predictions[seed].update(
            unit=unit,
            release_reasons=release.decision.reasons,
            eligible=[[c.eligible for c in w.counts[len(suite.probes) :]] for w in windows],
            status=[w.decision.outcome for w in windows],
            evidence=[w.digest for w in windows],
            release_digest=release.digest,
        )
        for window in [base, *candidates]:
            calls += len(window.samples)
            tokens += sum(s.tokens for s in window.samples if s.tokens is not None)
            missing += sum(s.tokens is None for s in window.samples)
        predictions[seed]["failed_slots"] = sum(
            c.failed_slots for w in windows for c in w.counts[len(suite.probes) :]
        )
    rows: list[Row] = [
        dict(
            predictions[i],
            cell=f"{cell.scenario}-{percent}",
            label=cell.label,
            expected_impact=cell.affected,
            seed=i,
        )
        for i, (cell, percent) in enumerate(jobs)
    ]
    scores = metrics(rows)
    for method, item in scores.items():
        if method != "release":
            item["unchanged_confirmations"] = [
                sum(r[method + "_count"] for r in rows if r["label"] == "control"),
                4 * sum(r["label"] == "control" for r in rows),
            ]
    strata = {}
    for name in sorted({r["cell"] for r in rows}):
        subset = [r for r in rows if r["cell"] == name]
        strata[name] = dict(
            total=len(subset),
            covered=sum(r["covered"] for r in subset),
            critical=sum(r["hard"] for r in subset),
            gates=dict(Counter(r["gate"] for r in subset)),
            scores={k: confusion(subset, k) for k in scores},
        )
    return dict(
        schema_version=1,
        split="development",
        protocol=dict(
            onset=1,
            windows=4,
            permutation_seed=417,
            draws=9999,
            alpha=0.05,
            bootstrap_seed=418,
            resamples=10000,
            shuffle_seed=419,
            minimum=30,
            maximum_exclusion=0.2,
            correction="Holm",
            analysis="kernel-v1",
        ),
        oracle_digest=Oracle(cells=tuple(dict.fromkeys(c for c, _ in jobs))).digest,
        versions={
            k: version(k) for k in ("numpy", "flightrec", "pydantic", "jsonschema", "pyyaml")
        },
        python=platform.python_version(),
        suite=suite.digest,
        calls=calls,
        known_synthetic_tokens=tokens,
        unknown_usage=missing,
        trajectories=len(rows),
        coverage=sum(r["covered"] for r in rows),
        scores=scores,
        strata=strata,
        rows=rows,
    )


def demo(suite: Suite) -> list[Comparison]:
    base = Simulator(scenario="baseline", window=0, percent=0, seed=0).run(suite, "demo")
    return [
        compare(
            base,
            Simulator(scenario=scenario, window=1, percent=100, seed=0).run(
                suite, "demo/" + scenario
            ),
            release=True,
        )
        for scenario in DEMO
    ]


DEMO: tuple[Scenario, ...] = (
    "unchanged",
    "paraphrase",
    "missing",
    "wrong_tool",
    "wrong_label",
    "latency",
    "timeout",
    "changed",
    "sparse",
)


def main(args: list[str]) -> int:
    try:
        suite = load(Path("../examples/suites/dev.yaml"))
        if args in (["demo"], ["demo", "--json"]):
            results = demo(suite)
            if len(args) == 2:
                print(
                    json.dumps(
                        [w.model_dump(mode="json") for w in results],
                        sort_keys=True,
                        allow_nan=False,
                    )
                )
            else:
                for name, w in zip(DEMO, results, strict=True):
                    counts = " ".join(
                        f"{c.probe}={c.eligible}/{c.planned}"
                        for c in w.counts[len(suite.probes) :]
                    )
                    print(name, w.decision.outcome, counts, ",".join(w.decision.reasons))
        elif len(args) == 2 and args[0] == "case":
            jobs = schedule(Path("../benchmark/scenarios/dev-oracle.json"))
            seed = int(args[1])
            if not 0 <= seed < len(jobs):
                raise ValueError
            cell, percent = jobs[seed]
            _, _, windows, release = trajectory(suite, seed, cell.scenario, percent)
            print(
                json.dumps(
                    dict(
                        windows=[w.model_dump(mode="json") for w in windows],
                        release=release.model_dump(mode="json"),
                        digests=[w.digest for w in windows],
                        release_digest=release.digest,
                    ),
                    sort_keys=True,
                    allow_nan=False,
                )
            )
        elif len(args) == 2 and args[0] == "sensitivity":
            from flightrec.benchmark.study import inspect_case

            print(
                json.dumps(
                    inspect_case(
                        suite, Path("../benchmark/scenarios/dev-oracle.json"), int(args[1])
                    ),
                    sort_keys=True,
                    allow_nan=False,
                )
            )
        elif args == ["sensitivity"]:
            from flightrec.benchmark.study import study

            print(
                json.dumps(
                    study(suite, Path("../benchmark/scenarios/dev-oracle.json")),
                    sort_keys=True,
                    allow_nan=False,
                    separators=(",", ":"),
                )
            )
        elif args == ["dev"]:
            print(
                json.dumps(
                    run(suite, Path("../benchmark/scenarios/dev-oracle.json")),
                    sort_keys=True,
                    allow_nan=False,
                    separators=(",", ":"),
                )
            )
        else:
            raise ValueError
    except (OSError, ValueError):
        print(
            "Use demo [--json], case INDEX, dev or sensitivity [INDEX] from backend",
            file=sys.stderr,
        )
        return 4
    return 0
