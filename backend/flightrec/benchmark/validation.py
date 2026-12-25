"""Paired development and sealed synthetic validation for sensitivity-v2."""

import json
import platform
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path

import numpy as np
from pydantic import Field

from flightrec.benchmark import predict, schedule
from flightrec.benchmark.holdout import score
from flightrec.benchmark.metrics import Row, metrics
from flightrec.domain import Observation, Plan, Probe, Suite, Window, identity
from flightrec.probes import parse
from flightrec.simulator import Scenario, Simulator
from flightrec.statistics import compare

SOURCE = Path("../examples/suites/dev.yaml")
ORACLE = Path("../benchmark/scenarios/dev-oracle.json")
METHODS = ("full", "contract", "exact", "threshold", "corrected")


class ValidationSource(Simulator):
    seed: int = Field(ge=14000, lt=17400)

    def sample(self, plan: Plan, probe: Probe, index: int) -> Observation:
        item = super().sample(plan, probe, index)
        if probe.name != "invoice" or not item.text:
            return item
        text = (
            item.text.replace("DEMO-0042", "EVAL-8231")
            .replace("DEMO-0043", "EVAL-8232")
            .replace("Payment received in full", "Settlement acknowledged")
            .replace("Paid", "Sent")
        )
        return item.model_copy(update={"text": text, "tokens": (len(text) + 3) // 4})


def detect(base: Window, candidates: list[Window]) -> Row:
    windows = [compare(base, w, strict=False) for w in candidates]
    row = predict(windows, compare(base, candidates[0], release=True))
    for i in (0, 2):
        for method in METHODS:
            row[method + str(i + 2)] = sorted(
                set(dict(windows[i].alerts)[method]) & set(dict(windows[i + 1].alerts)[method])
            )
    n = len(base.plan.suite.probes)
    counts = [*windows[0].counts, *(c for w in windows[1:] for c in w.counts[n:])]
    row.update(
        calls=sum(c.attempted for c in counts),
        tokens=sum(c.tokens for c in counts),
        unknown=sum(c.missing_usage for c in counts),
        realized_failures=sum(c.failed_slots for c in counts[n:]),
    )
    return row


type Assignment = tuple[Suite, int, Scenario, int, int, bool]


def generate(job: Assignment) -> Row:
    suite, seed, scenario, pct, onset, noisy = job
    source = Simulator if seed < 1000 else ValidationSource
    unit = str(identity(f"validation-v2/{seed}"))
    windows = []
    for i in range(5):
        kind: Scenario = (
            scenario
            if i >= onset
            else "wrong_label"
            if noisy
            else "unchanged"
            if i
            else "baseline"
        )
        w = source(
            seed=seed, scenario=kind, window=i, percent=pct if i >= onset else 2 if noisy else 0
        ).run(suite, unit)
        if i == 0 and noisy:
            w = Window(plan=w.plan.model_copy(update={"approved": True}), samples=w.samples)
        windows.append(w)
    return detect(windows[0], windows[1:])


def assignments(held: bool) -> tuple[list[Assignment], list[Row]]:
    data = SOURCE.read_bytes()
    if held:
        data = data.replace(b"DEMO-0042", b"EVAL-8231")
    suite = Suite(probes=parse(data, yaml_input=True).probes, repetitions=600)
    jobs: list[Assignment] = []
    truth: list[Row] = []
    for cell, p in schedule(ORACLE):
        for _ in range(10 if held else 1):
            i = len(jobs)
            onset = 3 if held and i % 2 else 1
            jobs.append((suite, i + (14000 if held else 0), cell.scenario, p, onset, False))
            truth.append(
                dict(
                    cell=f"{cell.scenario}-{p}",
                    label=cell.label,
                    expected=cell.affected,
                    onset=onset,
                )
            )
    for i in range(200):
        onset = 3 if held and i % 2 else 1
        label = "control" if i < 100 else "harmful"
        jobs.append(
            (
                suite,
                len(jobs) + (14000 if held else 0),
                "wrong_label",
                2 if i < 100 else 7,
                onset,
                True,
            )
        )
        truth.append(
            dict(
                cell="noise-" + label,
                label=label,
                expected=[] if i < 100 else ["classifier"],
                onset=onset,
            )
        )
    return jobs, truth


def summarize(rows: list[Row]) -> Row:
    summary = score(rows)
    summary["release_at_w1"] = metrics([r for r in rows if r["onset"] == 1])["release"]
    del summary["scores"]["release"]
    for s in summary["scores"].values():
        s["unchanged_windows"][1] = 4 * sum(r["label"] == "control" for r in rows)
    # Bootstrap complete trajectories within each cell, including correlated workflows.
    rng = np.random.default_rng(418)
    totals = np.zeros((10000, 3), dtype=np.int64)
    strata = {}
    for cell in sorted({r["cell"] for r in rows}):
        group = [r for r in rows if r["cell"] == cell]
        counts = []
        for row in group:
            keys = row["full" + str(row["full"])] if row["full"] else []
            found = {key.split("/")[0] for key in keys}
            actual = set(row["expected"])
            counts.append((len(found & actual), len(found), len(actual)))
        weights = rng.multinomial(len(group), [1 / len(group)] * len(group), size=10000)
        totals += weights @ np.array(counts)
        strata[cell] = dict(
            covered=sum(r["covered"] for r in group),
            confirmed=sum(bool(r["full"]) for r in group),
            realized=sum(r["realized_failures"] for r in group),
            gates=dict(Counter(r["gate"] for r in group)),
        )
    hits, predicted, expected = totals.T
    for label, denominator in (("precision", predicted), ("recall", expected)):
        valid = denominator > 0
        summary["impact"]["graph"][label + "_ci95"] = (
            np.percentile(hits[valid] / denominator[valid], [2.5, 97.5]).tolist()
            if valid.any()
            else None
        )
    summary.update(
        strata=strata,
        units=len(rows),
        calls=sum(r["calls"] for r in rows),
        known_tokens=sum(r["tokens"] for r in rows),
        unknown=sum(r["unknown"] for r in rows),
    )
    return summary


def run(held: bool) -> None:
    start = time.monotonic()
    out = Path("../benchmark/results") / ("heldout-v2" if held else "development-v2")
    if held and Path("../docs/research/heldout-v2-summary.json").exists():
        raise FileExistsError("validation split already retired")
    out.mkdir(parents=True, exist_ok=not held)
    files = [
        *Path("flightrec").rglob("*.py"),
        Path("uv.lock"),
        SOURCE,
        ORACLE,
        Path("../docs/research/protocol.md"),
        Path("../docs/research/protocol-v2.md"),
    ]
    freeze = {str(p): sha256(p.read_bytes()).hexdigest() for p in sorted(files)}
    (out / "freeze.json").write_text(json.dumps(freeze, indent=2))
    jobs, truth = assignments(held)
    order = np.random.default_rng(421).permutation(len(jobs)).tolist()
    predictions = {}
    with ProcessPoolExecutor(max_workers=4) as pool:
        for i, row in zip(
            order, pool.map(generate, (jobs[j] for j in order), chunksize=4), strict=True
        ):
            predictions[i] = row
            if len(predictions) % 100 == 0:
                print(len(predictions), round(time.monotonic() - start, 2), flush=True)
    sealed = json.dumps(predictions, sort_keys=True, allow_nan=False)
    (out / "predictions.json").write_text(sealed)
    rows = []
    for i, labels in enumerate(truth):
        r = dict(predictions[i], **labels, seed=jobs[i][1])
        if r["onset"] == 3 and r["label"] != "control":
            for method in METHODS:
                r[method] = 4 if r[method + "4"] else 0
        rows.append(r)
    (out / "rows.json").write_text(json.dumps(rows, allow_nan=False))
    result: Row = dict(
        primary=summarize(rows[:-200]),
        noisy=summarize(rows[-200:]),
        seal=sha256(sealed.encode()).hexdigest(),
        hardware=platform.processor(),
        python=platform.python_version(),
        seconds=time.monotonic() - start,
    )
    (out / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False))
    for name in ("primary", "noisy"):
        print(name, result[name]["scores"]["full"], result[name]["impact"])
    print(result["seconds"])


if __name__ == "__main__":
    if sys.argv[1:] not in (["dev"], ["heldout"]):
        raise SystemExit("choose dev or heldout")
    run(sys.argv[1] == "heldout")
