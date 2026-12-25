"""Strict deterministic contract evaluation."""

from functools import lru_cache

from flightrec.domain import Contract, Observation, Result
from flightrec.probes import strict, validator


def evaluate(c: Contract, s: Observation) -> Result:
    if not s.eligible or s.text is None:
        return Result(
            status="not_applicable", reason=s.status if s.status != "ok" else "incomplete"
        )
    try:
        return content(c, s.text, s.tool, s.arguments, type(c.expected).__name__)
    except ValueError:
        return Result(status="error", reason="unsupported_definition")


@lru_cache(maxsize=1024)
def content(
    c: Contract, text: str, tool: str | None, args: str | None, expected_type: str
) -> Result:
    kind = c.kind
    if kind == "max_length":
        ok = isinstance(c.expected, int) and len(text) <= c.expected
    elif kind == "allowed":
        ok = text in c.choices
    elif kind == "expected":
        ok = text == c.expected
    elif kind == "tool":
        ok = tool == c.expected
    else:
        try:
            data = strict((args or "") if kind == "arguments" else text)
        except ValueError:
            return Result(status="fail", reason="invalid_json")
        if kind in ("json_schema", "arguments"):
            ok = validator(c.definition or "").is_valid(data)
        else:
            present = isinstance(data, dict) and c.field in data
            if kind == "equals":
                ok = (
                    present
                    and type(data[c.field]).__name__ == expected_type
                    and data[c.field] == c.expected
                )
            elif kind == "required":
                ok = present
            else:
                ok = isinstance(data, dict) and not present
    return Result(
        status="pass" if ok else "fail",
        reason="satisfied" if ok else kind + ("/" + c.field if c.field else ""),
    )
