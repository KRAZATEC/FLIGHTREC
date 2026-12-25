"""Compare pinned windows. Only normalized data and controlled metadata enter here."""

from collections import Counter, defaultdict
from datetime import timedelta
from typing import Literal
from uuid import UUID

from flightrec.contracts import evaluate
from flightrec.domain import Decision, Feature, Probe, Record, Window
from flightrec.features import extract
from flightrec.statistics.kernels import DRAWS, SEED, Signal, Value, holm, measure


class Counts(Record):
    probe: str
    planned: int
    attempted: int
    successful: int
    eligible: int
    excluded: tuple[tuple[str, int], ...]
    missing_usage: int
    tokens: int
    failed_slots: int
    failures: tuple[tuple[str, int], ...]
    slots: tuple[int, ...]


class Comparison(Record):
    baseline: UUID
    candidate: UUID
    controls: tuple[str, str]
    endpoints: tuple[str, str]
    suite_revisions: tuple[str, str]
    strict_policy: bool
    kind: Literal["monitoring", "release", "incompatible"]
    counts: tuple[Counts, ...]
    family: tuple[Signal, ...]
    decision: Decision
    alerts: tuple[tuple[str, tuple[str, ...]], ...]
    rng: str = "PCG64"
    seed: int = SEED
    draws: int = DRAWS
    alpha: float = 0.05
    correction: str = "Holm"
    kernel: str = "kernel-v1"


class Summary:
    def __init__(self, w: Window, p: Probe):
        rows = [s for s in w.samples if s.probe == p.name]
        valid = [s for s in rows if s.eligible]
        total = w.plan.suite.repetitions
        excluded = Counter(
            s.status if s.status != "ok" else "incomplete" for s in rows if not s.eligible
        )
        if total > len(rows):
            excluded["absent"] = total - len(rows)
        self.outputs = {(s.text, s.tool, s.arguments) for s in valid}
        self.values: dict[str, list[Value]] = defaultdict(list)
        self.errors: set[str] = set()
        failed = set()
        # Identical payloads share extraction work only within this probe and window.
        # Count each slot separately even when its content is identical.
        cache: dict[tuple[object, ...], tuple[Feature, ...]] = {}
        for s in rows:
            key = (
                s.status,
                s.text,
                s.tool,
                s.arguments,
                s.latency_ms,
                s.tokens,
                s.refusal,
                s.finish,
            )
            if key not in cache:
                cache[key] = extract(p, s)
            for f in cache[key]:
                if f.key.startswith("contract/") and f.value is False:
                    failed.add(s.index)
                if f.value is not None:
                    self.values[f.key].append(f.value)
                elif f.key.startswith("contract/"):
                    self.errors.add(f.key)
        self.failures = {
            k: v.count(False)
            for k, v in self.values.items()
            if k.startswith("contract/") and False in v
        }
        self.counts = Counts(
            probe=p.name,
            planned=total,
            attempted=sum(s.status not in ("cancelled", "budget_exhausted") for s in rows),
            successful=sum(s.status == "ok" for s in rows),
            eligible=len(valid),
            excluded=tuple(sorted(excluded.items())),
            missing_usage=sum(s.tokens is None for s in rows),
            tokens=sum(s.tokens for s in rows if s.tokens is not None),
            failed_slots=len(failed),
            failures=tuple(sorted(self.failures.items())),
            slots=tuple(sorted(s.index for s in valid)),
        )


def signals(p: Probe) -> list[str]:
    keys = [f"contract/{i}/{c.kind}" for i, c in enumerate(p.contracts)]
    if p.family == "invoice":
        keys += [
            "parse",
            *["presence/" + str(c.field) for c in p.contracts if c.kind == "required"],
        ]
    else:
        keys.append("tool" if p.family == "support" else "label")
    return list(dict.fromkeys([*keys, "length", "latency", "timeout"]))


def compare(
    base: Window, current: Window, *, release: bool = False, strict: bool = True
) -> Comparison:
    a, b = base.plan, current.plan
    expected_analysis = a.suite.kernel
    sensitive = expected_analysis != "kernel-v1"
    compatible = (
        a.suite.digest == b.suite.digest
        and a.analysis == b.analysis == expected_analysis
        and (release or a.endpoint == b.endpoint)
    )
    problems: list[str] = []
    if not compatible:
        problems.append("incompatible")
    if not a.approved or not timedelta(0) < b.at - a.at <= timedelta(days=30) or a.id == b.id:
        problems.append("invalid_baseline")
    if not a.independent or not b.independent:
        problems.append("dependence")
    hard: list[str] = []
    family = []

    exact: set[str] = set()
    contracts: set[str] = set()
    left = {p.name: Summary(base, p) for p in a.suite.probes}
    right = {p.name: Summary(current, p) for p in b.suite.probes}
    counts = [s.counts for s in (*left.values(), *right.values())]
    for probe in a.suite.probes:
        if any(
            probe.contracts[int(key.split("/")[1])].critical
            for key in left[probe.name].failures
        ):
            problems.append("critical_baseline")
    invalid = problems[0] if problems else ""
    for p in b.suite.probes:
        y = right[p.name]
        x = left.get(p.name)
        if strict:
            hard.extend(
                f"{p.name}/{k}"
                for k in y.failures
                if p.contracts[int(k.split("/")[1])].critical
                and (
                    not k.endswith("/required")
                    or any(
                        evaluate(p.contracts[int(k.split("/")[1])], s).reason.startswith(
                            "required/"
                        )
                        for s in current.samples
                        if s.probe == p.name
                    )
                )
            )
        if x is None:
            continue
        if y.outputs - x.outputs:
            exact.add(p.name)
        if y.failures.keys() - x.failures.keys():
            contracts.add(p.name)
        reason = invalid
        if x.errors or y.errors:
            reason = "unsupported"
        elif min(x.counts.eligible, y.counts.eligible) < 30 or any(
            s.counts.eligible * 5 < s.counts.planned * 4 for s in (x, y)
        ):
            reason = "insufficient_data"
        if reason and not invalid:
            problems.append(p.name + "/" + reason)
        for key in signals(p):
            skip = invalid if key == "timeout" else reason
            if min(len(x.values[key]), len(y.values[key])) * 5 < 4 * a.suite.repetitions:
                skip = skip or "missing_signal"
            family.append(
                measure(
                    p.name + "/" + key, x.values[key], y.values[key], skip, sensitive=sensitive
                )
            )
    adjusted = iter(holm([s.p for s in family if s.p is not None]))
    family = [
        s.model_copy(update={"adjusted": next(adjusted)}) if s.p is not None else s
        for s in family
    ]
    harmful = {
        s.key for s in family if s.flagged and "/contract/" in s.key and s.direction == "down"
    }
    warnings = {
        ("operational/" if s.key.endswith(("/latency", "/timeout")) else "behavioural/") + s.key
        for s in family
        if s.flagged and "/contract/" not in s.key
    }
    if hard:
        decision = Decision(
            outcome="block",
            reasons=tuple(["critical/" + k for k in hard] + problems),
            hard=tuple(hard),
        )
    elif problems:
        decision = Decision(outcome="inconclusive", reasons=tuple(problems))
    elif harmful:
        decision = Decision(
            outcome="block" if release else "warn",
            reasons=tuple(
                ("harmful/" if release else "suspected/") + k for k in sorted(harmful)
            ),
        )
    elif warnings:
        decision = Decision(outcome="warn", reasons=tuple(sorted(warnings)))
    else:
        decision = Decision(outcome="pass", reasons=("complete",))
    feature = [s for s in family if "/contract/" not in s.key]
    feature_p = iter(holm([s.p for s in feature if s.p is not None]))
    corrected = {
        s.key.split("/")[0]
        for s in feature
        if s.p is not None and next(feature_p) <= 0.05 and s.practical
    }
    alerts = {
        "exact": exact,
        "contract": contracts,
        "threshold": {s.key.split("/")[0] for s in feature if s.practical},
        "corrected": corrected,
        "full": harmful,
    }
    return Comparison(
        kernel=expected_analysis,
        baseline=a.id,
        candidate=b.id,
        controls=(a.digest, b.digest),
        endpoints=(a.endpoint, b.endpoint),
        suite_revisions=(a.suite.digest, b.suite.digest),
        strict_policy=strict,
        kind="incompatible" if not compatible else "release" if release else "monitoring",
        counts=tuple(counts),
        family=tuple(family),
        decision=decision,
        alerts=tuple((k, tuple(sorted(v)) if not problems else ()) for k, v in alerts.items()),
    )
