"""Join sealed predictions to evaluator-only labels."""

from collections import Counter
from typing import Any

import numpy as np

from flightrec.statistics.kernels import wilson

type Row = dict[str, Any]


def ratio(n: int, d: int) -> float | None:
    return n / d if d else None


def confusion(rows: list[Row], method: str) -> Row:
    positive = [r for r in rows if r["label"] == "harmful"]
    tp = sum(bool(r[method]) for r in positive)
    fp = sum(bool(r[method]) for r in rows) - tp
    fn = len(positive) - tp
    return dict(
        tp=tp,
        fp=fp,
        fn=fn,
        tn=len(rows) - tp - fp - fn,
        precision=ratio(tp, tp + fp),
        recall=ratio(tp, tp + fn),
        f1=ratio(2 * tp, 2 * tp + fp + fn),
    )


def metrics(rows: list[Row], extra: tuple[str, ...] = ()) -> Row:
    controls = [r for r in rows if r["label"] == "control"]
    result: Row = {}
    # Identical within-cell resampling indices across methods preserve pairing.
    cells = sorted({r["cell"] for r in rows})
    groups = [[i for i, r in enumerate(rows) if r["cell"] == c] for c in cells]
    rng = np.random.Generator(np.random.PCG64(418))
    weights = np.zeros((10000, len(rows)), dtype=np.int16)
    for group in groups:
        weights[:, group] = rng.multinomial(
            len(group), [1 / len(group)] * len(group), size=10000
        )
    reference = None
    for method in ("full", "contract", "exact", "threshold", "corrected", "release", *extra):
        item = confusion(rows, method)
        false = sum(bool(r[method]) for r in controls)
        delays = [r[method] - 1 for r in rows if r["label"] == "harmful" and r[method]]
        item.update(
            unchanged=[false, len(controls)],
            unchanged_ci=wilson(false, len(controls)),
            delay_windows=dict(sorted(Counter(delays).items())),
            censored=item["fn"],
        )
        truth = np.array([r["label"] == "harmful" for r in rows])
        pred = np.array([bool(r[method]) for r in rows])
        tp = weights @ (truth & pred)
        actual = weights @ truth
        detected = weights @ pred
        with np.errstate(invalid="ignore"):
            scores = np.array([tp / detected, tp / actual, 2 * tp / (actual + detected)])
        if reference is None:
            reference = scores
        for label, values in (("ci95", scores), ("delta_vs_full", scores - reference)):
            item[label] = {
                k: np.nanpercentile(v, [2.5, 97.5]).tolist() if np.isfinite(v).any() else None
                for k, v in zip(("precision", "recall", "f1"), values, strict=True)
            }
        result[method] = item
    return result
