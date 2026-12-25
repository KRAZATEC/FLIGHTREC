"""Paired development experiment. The simulator receives assignments, the kernel never does."""

from collections import Counter
from pathlib import Path

import numpy as np

from flightrec.benchmark import Cell, predict, schedule, trajectory
from flightrec.benchmark.metrics import Row, confusion, metrics
from flightrec.domain import SensitivitySuite, Suite
from flightrec.statistics import Comparison
from flightrec.statistics.monitoring import clean_power, diagnose, evidence

EXTRA = ("ten_points", "three_points", "review")


def summarize(rows: list[Row]) -> Row:
    scores = metrics(rows, EXTRA)
    stages = {}
    for method in EXTRA[:2]:
        stages[method] = {
            stage: sum(r[f"{method}_{stage}"] for r in rows)
            for stage in ("decline", "effect", "raw", "corrected")
        }
    return dict(
        trajectories=len(rows),
        windows=4 * len(rows),
        covered=sum(r["covered"] for r in rows),
        calls=sum(r["calls"] for r in rows),
        known_synthetic_tokens=sum(r["tokens"] for r in rows),
        unknown_usage=sum(r["missing"] for r in rows),
        gates=dict(Counter(r["gate"] for r in rows)),
        scores=scores,
        stages=stages,
    )


def experiment(
    suite: Suite, jobs: list[tuple[Cell, int]], seed: int
) -> tuple[list[Comparison], Comparison]:
    if len(jobs) != 320 or not 0 <= seed < 520:
        raise ValueError("unknown development index")
    if seed < 320:
        cell, p = jobs[seed]
        _, _, windows, release = trajectory(suite, seed, cell.scenario, p)
    else:
        _, _, windows, release = trajectory(
            suite, seed, "wrong_label", 2 if seed < 420 else 7, noisy=True
        )
    return windows, release


def inspect_case(suite: Suite, oracle: Path, seed: int) -> Row:
    jobs = schedule(oracle)
    result: Row = {}
    for plan in (suite, SensitivitySuite(probes=suite.probes, repetitions=300)):
        windows, release = experiment(plan, jobs, seed)
        result[windows[0].kernel] = dict(
            windows=[w.model_dump(mode="json") for w in windows],
            release=release.model_dump(mode="json"),
            evidence=[
                evidence(w, 0.10 if plan.repetitions == 60 else 0.03).model_dump(mode="json")
                for w in windows
            ],
            diagnostics=diagnose(windows),
            digests=[w.digest for w in windows],
            release_digest=release.digest,
        )
    return result


def evaluate(suite: Suite, oracle: Path) -> Row:
    jobs = schedule(oracle)
    if len(jobs) != 320:
        raise ValueError("unexpected development matrix")
    predictions: dict[int, Row] = {}
    for index in np.random.Generator(np.random.PCG64(419)).permutation(520):
        seed = int(index)
        windows, release = experiment(suite, jobs, seed)
        row = predict(windows, release)
        row.update(diagnose(windows))
        active = "ten_points" if suite.repetitions == 60 else "three_points"
        if row[active] != row["full"]:
            raise RuntimeError("counterfactual does not reproduce kernel")
        counts = (
            *windows[0].counts,
            *(c for w in windows[1:] for c in w.counts[len(suite.probes) :]),
        )
        row.update(
            seed=seed,
            calls=sum(c.attempted for c in counts),
            tokens=sum(c.tokens for c in counts),
            missing=sum(c.missing_usage for c in counts),
            critical=bool(release.decision.hard),
            release_digest=release.digest,
            baseline_failures=[c.failed_slots for c in windows[0].counts[: len(suite.probes)]],
            digests=[w.digest for w in windows],
            failures=[[c.failed_slots for c in w.counts[len(suite.probes) :]] for w in windows],
        )
        predictions[seed] = row
    # Join only after every prediction in this profile has been finalized.
    for i, (cell, p) in enumerate(jobs):
        predictions[i].update(label=cell.label, cell=f"{cell.scenario}-{p}", magnitude=p)
    for i in range(320, 520):
        label = "control" if i < 420 else "harmful"
        predictions[i].update(label=label, cell="noise-" + label)
    rows = [predictions[i] for i in range(520)]
    original = rows[:320]
    magnitude = {}
    for p in (5, 20, 50):
        subset = [r for r in original if r["label"] == "harmful" and r["magnitude"] == p]
        magnitude[p] = dict(
            total=len(subset),
            windows=4 * len(subset),
            detected={
                k: sum(bool(r[k]) for r in subset)
                for k in (*EXTRA, "full", "contract", "release")
            },
            stages={
                k: sum(r[k] for r in subset)
                for k in subset[0]
                if k.startswith(("ten_points_", "three_points_"))
            },
        )
    strata = {}
    for name in sorted({r["cell"] for r in original}):
        group = [r for r in original if r["cell"] == name]
        strata[name] = {m: confusion(group, m) for m in ("full", "review", "contract")}
    return dict(
        suite=suite.digest,
        analysis=windows[0].kernel,
        original=summarize(original),
        noisy=summarize(rows[320:]),
        magnitude=magnitude,
        strata=strata,
        rows=rows,
    )


def study(suite: Suite, oracle: Path) -> Row:
    if suite.repetitions != 60 or [p.name for p in suite.probes] != [
        "invoice",
        "support",
        "classifier",
    ]:
        raise ValueError("requires development suite")
    return dict(
        schema_version=1,
        split="development",
        protocol=dict(
            version="sensitivity-v1",
            slots=[60, 300],
            contract_floors=[0.10, 0.03],
            alpha=0.05,
            planned_signals=22,
            holm=True,
            bootstrap_seed=418,
            resamples=10000,
            draws=9999,
            permutation_seed=417,
            shuffle_seed=419,
            onset=1,
            primary=[0, 319],
            stationary=[320, 419],
            changed=[420, 519],
            baseline_error=0.02,
            changed_error=0.07,
        ),
        power={n: clean_power(n) for n in range(60, 301, 60)},
        original_budget=evaluate(suite, oracle),
        expanded_budget=evaluate(
            SensitivitySuite(probes=suite.probes, repetitions=300), oracle
        ),
    )
