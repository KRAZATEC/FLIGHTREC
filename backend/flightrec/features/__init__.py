"""Versioned signals from normalized observations only."""

from flightrec.contracts import evaluate
from flightrec.domain import Feature, Observation, Probe
from flightrec.probes import strict


def extract(probe: Probe, s: Observation) -> tuple[Feature, ...]:
    features = [
        Feature(
            key="timeout",
            kind="binary",
            value=s.status == "timeout"
            if s.status not in ("budget_exhausted", "cancelled")
            else None,
        )
    ]
    if not s.eligible or s.text is None:
        return tuple(features)
    for i, c in enumerate(probe.contracts):
        status = evaluate(c, s).status
        features.append(
            Feature(
                key=f"contract/{i}/{c.kind}",
                kind="binary",
                value=status == "pass" if status in ("pass", "fail") else None,
            )
        )
    features.extend(
        [
            Feature(key="length", kind="numeric", value=len(s.text)),
            Feature(key="latency", kind="numeric", value=s.latency_ms),
            Feature(key="usage", kind="numeric", value=s.tokens),
            Feature(key="refusal", kind="binary", value=s.refusal),
            Feature(key="finish", kind="category", value=s.finish),
        ]
    )
    if probe.family == "invoice":
        try:
            data = strict(s.text)
            parsed = True
        except ValueError:
            data = None
            parsed = False
        features.append(Feature(key="parse", kind="binary", value=parsed))
        features.append(
            Feature(key="root", kind="category", value=type(data).__name__ if parsed else None)
        )
        for c in probe.contracts:
            if c.kind == "required":
                features.append(
                    Feature(
                        key="presence/" + str(c.field),
                        kind="binary",
                        value=isinstance(data, dict) and c.field in data,
                    )
                )
    elif probe.family == "support":
        features.append(Feature(key="tool", kind="category", value=s.tool or "<none>"))
        features.append(
            Feature(key="tool_count", kind="numeric", value=int(s.tool is not None))
        )
    else:
        features.append(Feature(key="label", kind="category", value=s.text))
    return tuple(features)
