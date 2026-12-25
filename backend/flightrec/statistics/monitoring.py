"""Development-only sensitivity analysis of completed monitoring pairs."""

from math import comb

from flightrec.domain import Record
from flightrec.statistics import Comparison
from flightrec.statistics.kernels import fisher


class Evidence(Record):
    """Per-window contract keys passing successive checks. Review is descriptive only."""

    decline: tuple[str, ...] = ()
    effect: tuple[str, ...] = ()
    raw: tuple[str, ...] = ()
    corrected: tuple[str, ...] = ()
    review: tuple[str, ...] = ()


def evidence(w: Comparison, floor: float) -> Evidence:
    if floor not in (0.03, 0.10):
        raise ValueError("unsupported development floor")
    if w.decision.outcome == "inconclusive":
        return Evidence()
    drops = [
        s
        for s in w.family
        if "/contract/" in s.key
        and s.effect is not None
        and s.effect < 0
        and s.rates is not None
    ]
    practical = [s for s in drops if s.effect is not None and -s.effect >= floor]
    raw = [s for s in practical if s.p is not None and s.p <= w.alpha]
    return Evidence(
        decline=tuple(s.key for s in drops),
        effect=tuple(s.key for s in practical),
        raw=tuple(s.key for s in raw),
        corrected=tuple(s.key for s in raw if s.adjusted is not None and s.adjusted <= w.alpha),
        review=tuple(
            s.key
            for s in drops
            if s.rates and s.rates[0] == 1 and round((1 - s.rates[1]) * s.m) >= 2
        ),
    )


def matches(keys: list[tuple[str, ...]]) -> tuple[int, ...]:
    if len(keys) != 4:
        raise ValueError("two disjoint pairs required")
    return tuple(i + 2 for i in (0, 2) if set(keys[i]).intersection(keys[i + 1]))


def diagnose(windows: list[Comparison]) -> dict[str, int]:
    """Keep observational warnings independent from statistical detection."""
    if (
        len(windows) != 4
        or len({w.candidate for w in windows}) != 4
        or len({(w.baseline, w.controls[0], w.kernel) for w in windows}) != 1
        or any(
            w.kind == "release" or w.candidate == w.baseline or w.strict_policy for w in windows
        )
    ):
        raise ValueError("invalid monitoring series")
    result: dict[str, int] = {}
    for floor, method in ((0.10, "ten_points"), (0.03, "three_points")):
        records = [evidence(w, floor) for w in windows]
        for stage in ("decline", "effect", "raw", "corrected"):
            result[f"{method}_{stage}"] = sum(bool(getattr(r, stage)) for r in records)
        pairs = matches([r.corrected for r in records])
        result[method] = min(pairs, default=0)
    result["review"] = min(matches([r.review for r in records]), default=0)
    return result


def clean_power(n: int) -> tuple[int, float]:
    """Planning calculation limited to the fixed development grid and zero baseline errors."""
    if n not in (60, 120, 180, 240, 300):
        raise ValueError("unsupported sample size")
    k = next(i for i in range(n + 1) if i / n >= 0.03 and fisher(0, n, i, n) <= 0.05 / 22)
    q = sum(comb(n, j) * 0.05**j * 0.95 ** (n - j) for j in range(k, n + 1))
    return k, 1 - (1 - q * q) ** 2
