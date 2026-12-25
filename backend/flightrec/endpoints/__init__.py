"""Provider-independent adapter boundary. No URLs or secrets in the plan."""

from dataclasses import dataclass
from typing import Protocol

from flightrec.domain import Observation, Plan, Probe, Record
from flightrec.simulator import Simulator


class Capabilities(Record):
    tools: bool
    json_mode: bool
    usage: bool | None
    seed: bool | None


SIM = Capabilities(tools=True, json_mode=True, usage=True, seed=True)
CHAT = Capabilities(tools=True, json_mode=False, usage=None, seed=None)


@dataclass(frozen=True)
class Reply:
    sample: Observation
    retryable: bool = False
    retry_after: float = 0
    reason: str = "received"


class EndpointAdapter(Protocol):
    @property
    def capabilities(self) -> Capabilities: ...
    def invoke(self, plan: Plan, probe: Probe, index: int) -> Reply: ...


@dataclass(frozen=True)
class Local:
    simulator: Simulator
    capabilities: Capabilities = SIM

    def invoke(self, plan: Plan, probe: Probe, index: int) -> Reply:
        s = self.simulator.sample(plan, probe, index)
        return Reply(s, s.status in ("timeout", "rate_limited"), reason=s.status)
