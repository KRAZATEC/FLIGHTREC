"""Durable run contracts shared by the API and worker."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt

from flightrec.simulator import Scenario


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Start(Input):
    endpoint_revision_id: UUID
    suite_revision_id: UUID
    kind: Literal["baseline", "candidate", "release", "confirm"]
    idempotency_key: str = Field(pattern="^[a-zA-Z0-9_.-]{8,96}$")
    call_cap: StrictInt = Field(ge=1, le=5400)
    token_cap: StrictInt = Field(ge=1, le=10000000)
    seed: StrictInt = Field(default=0, ge=0, lt=1000)
    scenario: Scenario = "unchanged"
    percent: StrictInt = Field(default=100, ge=0, le=100)


class Progress(Input):
    started_at: datetime | None = None
    ended_at: datetime | None = None
    counts: dict[str, dict[str, int]] = Field(default_factory=dict)
    total: int
    done: int = 0
    successful: int = 0
    eligible: int = 0
    calls: int = 0
    charged: int = 0
    known_tokens: int = 0
    unknown_attempts: int = 0
    in_flight_generation: int | None = None
    attempt: int = 0
    reason: str = "queued"
    retry_at: datetime | None = None


class Estimate(Input):
    slots: int
    per_attempt: int
    initial_tokens: int
    max_attempts: int
    cost: None = None


class Status(Input):
    id: UUID
    plan_id: UUID
    state: str
    kind: str
    progress: Progress
    call_cap: int
    token_cap: int
    token_bound: int
    cost: None = None


class Draft(Input):
    run_id: UUID
    days: StrictInt = Field(default=30, ge=1, le=30)


class Baseline(Input):
    id: UUID
    run_id: UUID
    state: str
    expires_at: datetime
    digest: str
    eligible: int


class Compatibility(Input):
    kind: Literal["same_config", "planned_release", "incompatible"]
    reasons: list[str]
    differences: list[str] = Field(default_factory=list)


class Sample(Input):
    id: UUID
    probe_revision_id: UUID
    sample_index: int
    status: str
    attempts: int
    eligible: bool
    latency_ms: int | None
    tokens: int | None
    finish: str | None
    payload_state: str
    failed_contracts: list[int]
