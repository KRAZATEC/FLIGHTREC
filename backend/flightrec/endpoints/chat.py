"""One bounded chat-completions request. The worker provides approved bindings."""

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from time import monotonic

from flightrec.domain import Observation, Plan, Probe
from flightrec.endpoints import CHAT, Capabilities, Reply
from flightrec.endpoints.egress import LIMIT, ROUTE, Policy, Transport, Wire
from flightrec.probes import strict


@dataclass(frozen=True)
class Chat:
    policy: Policy
    url: str
    resolve: Callable[[str], Sequence[str]]
    transport: Transport
    credential: Callable[[], str] = field(repr=False)
    model: str
    temperature: float
    capabilities: Capabilities = CHAT

    def invoke(self, plan: Plan, probe: Probe, index: int) -> Reply:
        start = monotonic()

        def fail(status: str, reason: str, retry: bool = False, delay: float = 0) -> Reply:
            return Reply(
                Observation.model_validate(
                    dict(run_id=plan.id, probe=probe.name, index=index, status=status)
                ),
                retry,
                delay,
                reason,
            )

        if probe.name == "support" and not self.capabilities.tools:
            return fail("provider_error", "unsupported_tools")
        try:
            target = self.policy.pin(self.url, self.resolve)
            secret = self.credential()
            if not secret or not secret.isascii() or not secret.isprintable() or " " in secret:
                return fail("provider_error", "credential_unavailable")
        except Exception:
            return fail("provider_error", "policy_denied")
        body: dict[str, object] = {
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": probe.max_tokens,
            "messages": [{"role": "user", "content": probe.prompt}],
        }
        if probe.name == "support":
            body["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": "route",
                        "parameters": {
                            "type": "object",
                            "properties": {"queue": {"type": "string"}},
                            "required": ["queue"],
                        },
                    },
                }
            ]
        try:
            wire = self.transport.post(
                target,
                ROUTE,
                json.dumps(body, allow_nan=False).encode(),
                secret,
                connect=3,
                read=8,
                total=15,
                limit=LIMIT,
            )
        except TimeoutError:
            return fail("timeout", "timeout", True)
        except OSError:
            return fail("transport_error", "network", True)
        except Exception:
            return fail("provider_error", "adapter_error")
        if len(wire.body) > LIMIT:
            return fail("invalid_response", "oversize")
        if wire.status != 200:
            retry = wire.status in (408, 429, 500, 502, 503, 504)
            delay = (
                int(wire.retry_after)
                if wire.retry_after.isdecimal() and len(wire.retry_after) <= 6
                else 31
                if wire.retry_after
                else 0
            )
            reason = (
                "auth"
                if wire.status in (401, 403)
                else "redirect"
                if 300 <= wire.status < 400
                else "http_error"
            )
            return fail(
                "rate_limited" if wire.status == 429 else "provider_error",
                reason,
                retry and delay <= 30,
                delay,
            )
        try:
            return Reply(normalize(wire, plan, probe, index, int(1000 * (monotonic() - start))))
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            return fail("invalid_response", "protocol")


def normalize(wire: Wire, plan: Plan, probe: Probe, index: int, elapsed: int) -> Observation:
    obj = strict(wire.body.decode("utf8"))
    choices = obj["choices"]
    if not isinstance(choices, list) or len(choices) != 1:
        raise ValueError("expected one choice")
    choice = choices[0]
    msg = choice["message"]
    calls = msg.get("tool_calls", [])
    if not isinstance(calls, list) or len(calls) > 1:
        raise ValueError("unsupported tool count")
    tool = args = None
    if calls:
        tool = calls[0]["function"]["name"]
        args = calls[0]["function"]["arguments"]
        if not isinstance(tool, str) or not isinstance(args, str):
            raise ValueError("tool fields")
    finish = {"stop": "stop", "tool_calls": "tool", "length": "length"}[choice["finish_reason"]]
    content = msg.get("content")
    if content is None and (calls or msg.get("refusal")):
        content = ""
    usage = obj.get("usage")
    if usage is not None:
        if not isinstance(usage, dict):
            raise ValueError("invalid usage")
        total = usage.get("total_tokens")
        if total is not None and (type(total) is not int or not 0 <= total <= 1000000000):
            raise ValueError("invalid total")
    if msg.get("refusal") is not None and not isinstance(msg["refusal"], str):
        raise ValueError("invalid refusal")
    return Observation.model_validate(
        dict(
            run_id=plan.id,
            probe=probe.name,
            index=index,
            status="ok",
            text=content,
            tool=tool,
            arguments=args,
            finish=finish,
            latency_ms=elapsed,
            tokens=usage.get("total_tokens") if usage is not None else None,
            refusal=bool(msg["refusal"]) if msg.get("refusal") is not None else None,
        )
    )
