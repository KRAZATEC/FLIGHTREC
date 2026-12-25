"""Versioned, deeply immutable records for synthetic experiments."""

from datetime import UTC
from hashlib import sha256
from typing import Annotated, Literal, Self
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictInt, model_validator


def identity(key: str) -> UUID:
    return uuid5(NAMESPACE_URL, "flightrec:synthetic:v1:" + key)


class Record(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid", allow_inf_nan=False)
    schema_version: Literal[1] = 1

    @property
    def digest(self) -> str:
        return sha256(self.model_dump_json().encode()).hexdigest()


class Contract(Record):
    kind: Literal[
        "json_schema",
        "required",
        "forbidden",
        "equals",
        "allowed",
        "expected",
        "tool",
        "arguments",
        "max_length",
    ]
    field: str | None = Field(default=None, min_length=1, max_length=80)
    expected: str | int | bool | float | None = None
    choices: tuple[str, ...] = Field(default=(), max_length=64)
    definition: str | None = None
    critical: bool = False

    @model_validator(mode="after")
    def validate_fields(self) -> Self:
        if (self.kind in ("required", "forbidden", "equals")) != (self.field is not None):
            raise ValueError("invalid field")
        if (self.kind in ("json_schema", "arguments")) != (self.definition is not None):
            raise ValueError("invalid schema")
        if (self.kind == "allowed") != bool(self.choices) or len(set(self.choices)) != len(
            self.choices
        ):
            raise ValueError("invalid choices")
        if (self.kind in ("equals", "expected", "tool", "max_length")) != (
            self.expected is not None
        ):
            raise ValueError("invalid expectation")
        if self.kind == "max_length" and (type(self.expected) is not int or self.expected < 0):
            raise ValueError("invalid length")
        if self.kind in ("tool", "expected") and (
            not isinstance(self.expected, str) or not self.expected
        ):
            raise ValueError("invalid name")
        return self


class Probe(Record):
    name: str = Field(pattern=r"^(invoice|support|classifier)(-[0-9]{3})?$")

    @property
    def family(self) -> str:
        return self.name.partition("-")[0]

    prompt: str = Field(min_length=1, max_length=4096)
    max_tokens: int = Field(ge=64, le=512)
    contracts: tuple[Contract, ...] = Field(min_length=1, max_length=16)

    @model_validator(mode="after")
    def capabilities(self) -> Self:
        for c in self.contracts:
            if c.kind == "max_length":
                continue
            target = (
                "support"
                if c.kind in ("tool", "arguments")
                else "classifier"
                if c.kind in ("allowed", "expected")
                else "invoice"
            )
            if self.family != target:
                raise ValueError("unsupported probe capability")
        return self


class Suite(Record):
    probes: tuple[Probe, ...] = Field(min_length=1, max_length=100)
    repetitions: (
        Annotated[StrictInt, Field(ge=1, le=120)] | Annotated[StrictInt, Field(ge=600, le=600)]
    )

    @property
    def kernel(self) -> str:
        return {300: "sensitivity-v1", 600: "sensitivity-v2"}.get(self.repetitions, "kernel-v1")

    @model_validator(mode="after")
    def unique(self) -> Self:
        if (
            len(self.probes) * self.repetitions > 1800
            or sum(len(p.contracts) for p in self.probes) > 256
        ):
            raise ValueError("suite budget")
        if len({p.name for p in self.probes}) != len(self.probes):
            raise ValueError("duplicate probe")
        return self


class SensitivitySuite(Suite):
    """Fixed internal research plan. Public suite parsing retains the 120-slot limit."""

    repetitions: int = Field(ge=300, le=300)


class Plan(Record):
    id: UUID
    at: AwareDatetime
    suite: Suite | SensitivitySuite
    endpoint: str = "simulator-v1"
    analysis: str = "kernel-v1"
    approved: bool = False
    independent: bool = True

    @model_validator(mode="after")
    def utc(self) -> Self:
        if self.at.utcoffset() != UTC.utcoffset(None):
            raise ValueError("UTC required")
        return self


class Observation(Record):
    run_id: UUID
    probe: str
    index: int = Field(ge=0, lt=600)
    status: Literal[
        "ok",
        "transport_error",
        "rate_limited",
        "timeout",
        "provider_error",
        "cancelled",
        "budget_exhausted",
        "invalid_response",
    ]
    text: str | None = Field(default=None, max_length=16384)
    tool: str | None = Field(default=None, max_length=128)
    arguments: str | None = Field(default=None, max_length=16384)
    latency_ms: int | None = Field(default=None, ge=0, le=3600000)
    tokens: int | None = Field(default=None, ge=0)
    refusal: bool | None = None
    finish: Literal["stop", "length", "tool"] | None = None

    @model_validator(mode="after")
    def payload(self) -> Self:
        if self.status == "ok" and self.text is None:
            raise ValueError("missing normalized response")
        if self.status != "ok" and any(
            x is not None
            for x in (self.text, self.tool, self.arguments, self.refusal, self.finish)
        ):
            raise ValueError("unexpected payload")
        return self

    @property
    def eligible(self) -> bool:
        return self.status == "ok" and self.finish in ("tool", "stop")


class Window(Record):
    plan: Plan
    samples: tuple[Observation, ...]

    @model_validator(mode="after")
    def slots(self) -> Self:
        names = {p.name for p in self.plan.suite.probes}
        slots = set()
        for s in self.samples:
            if (
                s.run_id != self.plan.id
                or s.probe not in names
                or s.index >= self.plan.suite.repetitions
                or (s.probe, s.index) in slots
            ):
                raise ValueError("invalid or duplicated slot")
            slots.add((s.probe, s.index))
        return self


class Result(Record):
    status: Literal["pass", "fail", "error", "not_applicable"]
    reason: str


class Feature(Record):
    key: str
    value: bool | int | str | None
    kind: Literal["binary", "numeric", "category"]


class Decision(Record):
    outcome: Literal["pass", "block", "warn", "inconclusive"]
    reasons: tuple[str, ...]
    hard: tuple[str, ...] = ()
