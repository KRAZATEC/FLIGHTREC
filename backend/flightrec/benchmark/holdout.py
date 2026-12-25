"""Frozen holdout evaluator. Writes a separate seal before joining labels."""

import json
import platform
import time
from collections import Counter
from hashlib import sha256
from pathlib import Path

import numpy as np
from pydantic import Field

from flightrec.benchmark import predict, schedule
from flightrec.benchmark.metrics import Row, metrics, ratio
from flightrec.domain import Observation, Plan, Probe, Window, identity
from flightrec.probes import parse
from flightrec.simulator import Simulator
from flightrec.statistics import compare


class Trial(Simulator):
    seed: int = Field(ge=10000, lt=20000)

    def sample(self, plan: Plan, probe: Probe, index: int) -> Observation:
        s = super().sample(plan, probe, index)
        if s.text and probe.name == "invoice":
            text = (
                s.text.replace("DEMO-0042", "TEST-7159")
                .replace("DEMO-0043", "TEST-7160")
                .replace("Payment received in full", "Invoice has been settled")
                .replace("Paid", "Done")
            )
            return s.model_copy(update=dict(text=text, tokens=(len(text) + 3) // 4))
        return s


def detect(base: Window, candidates: list[Window]) -> Row:
    windows = [compare(base, w, strict=False) for w in candidates]
    row = predict(windows, compare(base, candidates[0], release=True))
    for i in (0, 2):
        for method in dict(windows[i].alerts):
            common = set(dict(windows[i].alerts)[method]) & set(
                dict(windows[i + 1].alerts)[method]
            )
            row[method + str(i + 2)] = sorted(common)
    return row


def score(rows: list[Row]) -> Row:
    scores = metrics(rows)
    for method, item in scores.items():
        if method == "release":
            continue
        item["early"] = sum(bool(r[method + "2"]) and r["onset"] == 3 for r in rows)
        item["delay_windows"] = dict(
            Counter(
                r[method] - r["onset"] for r in rows if r["label"] == "harmful" and r[method]
            )
        )
        item["unchanged_windows"] = [
            sum(r[method + "_count"] for r in rows if r["label"] == "control"),
            400,
        ]
    impact = {}
    for mode in ("graph", "all"):
        hits = fp = miss = 0
        for row in rows:
            truth = set(row["expected"])
            keys = row["full" + str(row["full"])] if row["full"] else []
            paths = {"invoice": "invoice", "support": "support", "classifier": "classifier"}
            found = {paths[k.split("/")[0]] for k in keys}
            if mode == "all" and found:
                found = set(paths)
            hits += len(found & truth)
            fp += len(found - truth)
            miss += len(truth - found)
        impact[mode] = dict(
            tp=hits,
            fp=fp,
            fn=miss,
            precision=ratio(hits, hits + fp),
            recall=ratio(hits, hits + miss),
        )
    return dict(scores=scores, impact=impact, covered=sum(r["covered"] for r in rows))


def main() -> None:
    start = time.monotonic()
    out = Path("../benchmark/results/heldout-v1")
    out.mkdir()
    files = [
        *Path("flightrec").rglob("*.py"),
        Path("uv.lock"),
        Path("../docs/research/protocol.md"),
        Path("../examples/suites/dev.yaml"),
        Path("../benchmark/scenarios/dev-oracle.json"),
    ]
    freeze = {str(p): sha256(p.read_bytes()).hexdigest() for p in sorted(files)}
    (out / "freeze.json").write_text(json.dumps(freeze, indent=2))
    suite = parse(
        Path("../examples/suites/dev.yaml").read_bytes().replace(b"DEMO-0042", b"TEST-7159"),
        yaml_input=True,
    )
    jobs = [
        job
        for job in schedule(Path("../benchmark/scenarios/dev-oracle.json"))
        for _ in range(10)
    ]
    predictions: dict[str, Row] = {}
    truth: dict[str, Row] = {}
    calls = tokens = unknown = 0
    for i in np.random.default_rng(419).permutation(len(jobs)).tolist():
        cell, percent = jobs[i]
        onset = 1 if i % 2 == 0 else 3
        unit = str(identity("holdout/" + str(i)))
        seed = 10000 + i
        base = Trial(seed=seed, scenario="baseline", percent=0, window=0).run(suite, unit)
        candidates = [
            Trial(
                seed=seed,
                scenario=cell.scenario if w >= onset else "unchanged",
                percent=percent,
                window=w,
            ).run(suite, unit)
            for w in range(1, 5)
        ]
        realized = 0
        for w in [base, *candidates]:
            calls += len(w.samples)
            tokens += sum(x.tokens or 0 for x in w.samples)
            unknown += sum(x.tokens is None for x in w.samples)
            if w is not base:
                valid: dict[str, Probe] = {p.name: p for p in suite.probes}
                from flightrec.contracts import evaluate

                realized += sum(
                    any(evaluate(c, x).status == "fail" for c in valid[x.probe].contracts)
                    for x in w.samples
                )
        predictions[unit] = detect(base, candidates)
        truth[unit] = dict(
            seed=seed,
            cell=f"{cell.scenario}-{percent}",
            label=cell.label,
            onset=onset,
            expected=cell.affected,
            realized_failures=realized,
        )
        if len(predictions) % 200 == 0:
            print(len(predictions), time.monotonic() - start, flush=True)
    (out / "predictions.json").write_text(json.dumps(predictions, sort_keys=True))
    rows = []
    for key, row in predictions.items():
        r = dict(row, **truth[key])
        for method in ("full", "exact", "threshold", "corrected", "contract"):
            if r["onset"] == 3:
                r[method] = 4 if r[method + "4"] else 0
        rows.append(r)
    (out / "rows.json").write_text(json.dumps(rows))
    summary = score(rows)
    summary["release_at_w1"] = metrics([r for r in rows if r["onset"] == 1])["release"]
    del summary["scores"]["release"]
    strata = {}
    for cell_name in sorted({r["cell"] for r in rows}):
        group = [r for r in rows if r["cell"] == cell_name]
        strata[cell_name] = dict(
            covered=sum(r["covered"] for r in group),
            confirmed=sum(bool(r["full"]) for r in group),
            realized=sum(r["realized_failures"] for r in group),
            gates=dict(Counter(r["gate"] for r in group)),
        )
    summary.update(
        strata=strata,
        calls=calls,
        known_tokens=tokens,
        unknown=unknown,
        seconds=time.monotonic() - start,
        hardware=platform.processor(),
        units=len(rows),
    )
    (out / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False))
    print(summary["scores"]["full"], summary["impact"], summary["seconds"])


if __name__ == "__main__":
    main()
