"""Observation ingestion boundary."""

from typing import Protocol

from flightrec.domain import Observation, Plan, Probe, Window


class Source(Protocol):
    def sample(self, plan: Plan, probe: Probe, index: int) -> Observation: ...


def collect(source: Source, plan: Plan, count: int | None = None) -> Window:
    n = count if count is not None else plan.suite.repetitions
    if not 0 <= n <= plan.suite.repetitions:
        raise ValueError("invalid slot count")
    return Window(
        plan=plan,
        samples=tuple(source.sample(plan, p, i) for p in plan.suite.probes for i in range(n)),
    )
