"""Public projections omit internal configs, prompt bodies and credential bindings."""

import json
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt

from flightrec.db.access import Role
from flightrec.domain import Suite
from flightrec.probes import parse


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Name(Input):
    name: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_. -]{0,63}$")


class Endpoint(Input):
    schema_version: Literal[1] = 1
    adapter: Literal["simulator-v1", "chat-v1"] = "simulator-v1"
    model: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}$")
    temperature: Annotated[StrictFloat, Field(ge=0, le=2)] = 0.0
    max_tokens: Annotated[StrictInt, Field(ge=64, le=512)] = 200
    credential_id: UUID | None = None


class NewEndpoint(Name):
    definition: Endpoint


class ContractInput(Input):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    schema_version: Literal[1] = 1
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
    field: str | None = None
    expected: str | int | bool | float | None = None
    choices: list[str] = Field(default_factory=list, max_length=64)
    definition: dict[str, Any] | None = None
    critical: bool = False


class ProbeInput(Input):
    schema_version: Literal[1] = 1
    name: str = Field(pattern=r"^(invoice|support|classifier)(-[0-9]{3})?$")
    prompt: str = Field(min_length=1, max_length=4096)
    max_tokens: StrictInt = Field(ge=64, le=512)
    contracts: list[ContractInput] = Field(min_length=1, max_length=16)


class SuiteInput(Input):
    schema_version: Literal[1]
    repetitions: (
        Annotated[StrictInt, Field(ge=1, le=120)] | Annotated[StrictInt, Field(ge=600, le=600)]
    )
    probes: list[ProbeInput] = Field(min_length=1, max_length=100)

    def validated(self) -> Suite:
        return parse(
            json.dumps(
                self.model_dump(exclude_unset=True), ensure_ascii=False, allow_nan=False
            ).encode()
        )


class NewSuite(Name):
    definition: SuiteInput


class Grant(Input):
    role: Role
    ttl_seconds: StrictInt = Field(default=3600, ge=60, le=2592000)


class Named(BaseModel):
    id: UUID
    name: str
    created_at: datetime


class EndpointSummary(BaseModel):
    adapter: str
    model: str
    temperature: float
    max_tokens: int


class SuiteSummary(BaseModel):
    probes: list[str]
    repetitions: int
    contract_count: int


class Revision(BaseModel):
    summary: EndpointSummary | SuiteSummary
    id: UUID
    resource_id: UUID
    schema_version: int
    digest: str
    created_at: datetime
    actor_id: UUID


class Reference(BaseModel):
    id: UUID
    generation: int
    revoked_at: datetime | None


class Token(BaseModel):
    id: UUID
    principal_id: UUID
    expires_at: datetime
    revoked_at: datetime | None


class Issued(BaseModel):
    id: UUID
    token: str
    expires_at: datetime
    role: Role


class Who(BaseModel):
    principal_id: UUID
    project_id: UUID | None
    expires_at: datetime


class Health(BaseModel):
    status: Literal["ok"]


class Error(BaseModel):
    code: str
    message: str
    request_id: UUID
    details: dict[str, str]
