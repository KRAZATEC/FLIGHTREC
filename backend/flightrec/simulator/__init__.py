"""Deterministic synthetic source. No provider transport or tool invocation."""

from datetime import UTC, datetime, timedelta
from functools import lru_cache
from hashlib import sha256
from typing import Literal

from pydantic import Field

from flightrec.domain import Observation, Plan, Probe, Record, Suite, Window, identity
from flightrec.observations import collect

type Scenario = Literal[
    "baseline",
    "unchanged",
    "paraphrase",
    "malformed",
    "missing",
    "wrong_value",
    "wrong_tool",
    "bad_args",
    "wrong_label",
    "refusal",
    "mixed",
    "latency",
    "timeout",
    "rate_limit",
    "usage",
    "changed",
    "sparse",
]


@lru_cache(maxsize=64)
def _probe_digest(probe: Probe) -> str:
    return probe.digest


class Simulator(Record):
    scenario: Scenario
    seed: int = Field(ge=0, lt=1000)
    window: int = Field(ge=0, le=4)
    percent: int = Field(ge=0, le=100)

    def sample(self, plan: Plan, probe: Probe, index: int) -> Observation:
        key = f"{self.seed}/{self.window}/{_probe_digest(probe)}/{index}"
        draw = sha256(f"{self.scenario}/{key}".encode()).digest()
        change = (
            self.scenario
            if int.from_bytes(draw[:8]) * 100 < self.percent * 2**64
            else "unchanged"
        )
        if change in ("timeout", "rate_limit"):
            return Observation(
                run_id=plan.id,
                probe=probe.name,
                index=index,
                status="timeout" if change == "timeout" else "rate_limited",
            )
        tool = args = None
        refused = False
        if probe.family == "invoice":
            text = '{"invoice_number":"DEMO-0042","amount":1200,"currency":"INR","note":"Paid"}'
            if change in ("missing", "mixed"):
                text = text.replace(',"currency":"INR"', "")
            elif change == "wrong_value":
                text = text.replace("0042", "0043")
            elif change == "malformed":
                text = text[:-1]
            elif change == "paraphrase":
                text = text.replace("Paid", "Payment received in full")
        elif probe.family == "support":
            text = ""
            tool = "discard" if change in ("wrong_tool", "mixed") else "route"
            args = '{"queue":42}' if change == "bad_args" else '{"queue":"billing"}'
        else:
            refused = change == "refusal"
            text = (
                "Cannot answer"
                if refused
                else "billing"
                if change == "wrong_label"
                else "shipping"
            )
        latency = 150 + sha256(key.encode()).digest()[0] % 2 * 10
        return Observation(
            run_id=plan.id,
            probe=probe.name,
            index=index,
            status="ok",
            text=text,
            tool=tool,
            arguments=args,
            refusal=refused,
            latency_ms=latency * (2 if change == "latency" else 1),
            tokens=None if change == "usage" else (len(text) + len(args or "") + 3) // 4,
            finish="tool" if tool else "stop",
        )

    def run(self, suite: Suite, unit: str) -> Window:
        if self.scenario == "changed":
            first, *rest = suite.probes
            suite = type(suite)(
                probes=(
                    first.model_copy(update={"prompt": "Revised synthetic request"}),
                    *rest,
                ),
                repetitions=suite.repetitions,
            )
        plan = Plan(
            id=identity(f"{unit}/{self.window}"),
            at=datetime(2026, 1, 1, tzinfo=UTC) + timedelta(hours=self.window),
            suite=suite,
            analysis=suite.kernel,
            approved=self.scenario == "baseline",
        )
        return collect(self, plan, 10 if self.scenario == "sparse" else None)
