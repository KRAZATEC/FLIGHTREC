"""Independent two-sample tests. Effect orientation is candidate minus baseline."""

from collections import Counter
from functools import lru_cache
from itertools import pairwise
from math import comb, sqrt
from statistics import median

import numpy as np
from numpy.typing import NDArray

from flightrec.domain import Record

DRAWS = 9999
SEED = 417
type Interval = tuple[float, float]
type Value = int | str | bool


@lru_cache(maxsize=512)
def fisher(a: int, n: int, b: int, m: int) -> float:
    if not (0 <= a <= n and 0 <= b <= m and n and m):
        raise ValueError("invalid margins")
    k = a + b
    observed = comb(n, a) * comb(m, b)
    # Walk adjacent hypergeometric masses with exact integer arithmetic.
    lo = max(0, k - m)
    weight = comb(n, lo) * comb(m, k - lo)
    tail = 0
    for i in range(lo, min(n, k) + 1):
        if weight <= observed:
            tail += weight
        weight = weight * (n - i) * (k - i) // ((i + 1) * (m - k + i + 1))
    return tail / comb(n + m, k)


def wilson(k: int, n: int) -> Interval:
    if n <= 0 or not 0 <= k <= n:
        raise ValueError("invalid rate")
    z = 1.959963984540054
    p = k / n
    center = p + z * z / (2 * n)
    radius = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    scale = 1 + z * z / n
    # Exact endpoints avoid excluding observed 0 or 1 through roundoff.
    return (
        0.0 if k == 0 else (center - radius) / scale,
        1.0 if k == n else (center + radius) / scale,
    )


def newcombe(a: int, n: int, b: int, m: int) -> Interval:
    x, y = a / n, b / m
    l1, u1 = wilson(a, n)
    l2, u2 = wilson(b, m)
    return y - x - sqrt((y - l2) ** 2 + (u1 - x) ** 2), y - x + sqrt(
        (u2 - y) ** 2 + (x - l1) ** 2
    )


def holm(values: list[float]) -> list[float]:
    result = [0.0] * len(values)
    last = 0.0
    for rank, i in enumerate(sorted(range(len(values)), key=values.__getitem__)):
        if not 0 <= values[i] <= 1:
            raise ValueError("invalid probability")
        last = min(1, max(last, (len(values) - rank) * values[i]))
        result[i] = last
    return result


@lru_cache(maxsize=1)
def assignments(n: int, m: int) -> NDArray[np.int32]:
    # Uniform shuffles of group labels on sorted pooled ranks, reused across ties.
    rng = np.random.Generator(np.random.PCG64(SEED))
    labels = np.broadcast_to(np.arange(n + m) < n, (DRAWS, n + m))
    return rng.permuted(labels, axis=1).cumsum(axis=1, dtype=np.int32)


@lru_cache(maxsize=2048)
def permutation(
    left: tuple[int, ...], right: tuple[int, ...], gaps: tuple[int, ...]
) -> tuple[float, float]:
    """Exact integer comparison of numerators. Nonempty gaps select energy distance."""
    n, m = sum(left), sum(right)
    totals = np.array(left, dtype=np.int64) + right
    cuts = totals.cumsum()
    prefix = assignments(n, m)[:, cuts - 1]
    counts = np.vstack([np.cumsum(left), prefix])
    delta = (n + m) * counts - n * cuts
    if gaps:
        # Integral of squared empirical CDF difference over consecutive support gaps.
        scores = ((delta[:, :-1] ** 2) * gaps).sum(axis=1)
        statistic = sqrt(2 * int(scores[0])) / (n * m)
    else:
        scores = np.abs(np.diff(delta, axis=1, prepend=0)).sum(axis=1)
        statistic = int(scores[0]) / (2 * n * m)
    return statistic, (1 + int(np.count_nonzero(scores[1:] >= scores[0]))) / (1 + DRAWS)


class Signal(Record):
    key: str
    n: int
    m: int
    effect: float | None = None
    threshold: float | None = None
    direction: str = ""
    statistic: float | None = None
    p: float | None = None
    adjusted: float | None = None
    reason: str = ""
    rates: tuple[float, float] | None = None
    intervals: tuple[Interval, Interval, Interval] | None = None
    practical: bool = False

    @property
    def flagged(self) -> bool:
        return self.practical and self.adjusted is not None and self.adjusted <= 0.05


def measure(
    key: str, a: list[Value], b: list[Value], skip: str = "", *, sensitive: bool = False
) -> Signal:
    n, m = len(a), len(b)
    if skip or min(n, m) < 30:
        return Signal(key=key, n=n, m=m, reason=skip or "insufficient_data")
    name = key.split("/", 1)[1]
    reason = "constant" if len(set(a + b)) == 1 else ""
    rates = None
    intervals = None
    if isinstance(a[0], bool):
        x, y = a.count(True), b.count(True)
        rates = (x / n, y / m)
        intervals = (wilson(x, n), wilson(y, m), newcombe(x, n, y, m))
        effect = (y * n - x * m) / (m * n)
        stat = abs(effect)
        p = None if reason else fisher(x, n, y, m)
        threshold = 0.03 if sensitive and name.startswith("contract/") else 0.10
        practical = abs(effect) >= threshold
        direction = "down" if effect < 0 else "up"
    else:
        ac, bc = Counter(a), Counter(b)
        keys = sorted(ac.keys() | bc.keys(), key=str if isinstance(a[0], str) else int)
        numeric = isinstance(a[0], int)
        gaps = tuple(int(j) - int(i) for i, j in pairwise(keys)) if numeric else ()
        stat, p = (
            (0.0, None)
            if reason
            else permutation(tuple(ac[k] for k in keys), tuple(bc[k] for k in keys), gaps)
        )
        if numeric:
            base = median([int(x) for x in a])
            effect = float(median([int(x) for x in b]) - base)
            threshold = max(100.0 if name == "latency" else 10.0, 0.2 * base)
            practical = (effect if name == "latency" else abs(effect)) >= threshold
            direction = "down" if effect < 0 else "up"
        else:
            effect = stat
            threshold = 0.15
            practical = effect >= threshold
            direction = str(max(keys, key=lambda k: bc[k] * n - ac[k] * m))
    return Signal(
        key=key,
        n=n,
        m=m,
        effect=effect,
        threshold=threshold,
        direction=direction if effect else "flat",
        statistic=stat,
        p=p,
        reason=reason,
        rates=rates,
        intervals=intervals,
        practical=practical,
    )
