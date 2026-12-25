"""Bounded self-contained evidence. Never extract, fetch or execute archive members."""

import hashlib
import io
import json
import zipfile
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import sqlalchemy as sa
from pydantic import BaseModel, ConfigDict, Field

from flightrec.analysis import Report, evaluate
from flightrec.db.repository import Body, Store
from flightrec.db.v4 import ledger
from flightrec.probes import check, pairs

LIMIT = 8 * 1024 * 1024
ZERO = "0" * 64


def encode(obj: object) -> bytes:
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode()


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def decode(data: bytes) -> Any:
    obj = json.loads(data.decode("utf8"), object_pairs_hook=pairs)
    check(obj)
    if encode(obj) != data:
        raise ValueError("noncanonical JSON")
    return obj


def append(s: Store, kind: str, resource: UUID, body: Body) -> str:
    from flightrec.db.v1 import projects

    project = s.scope.project
    s.db.execute(sa.select(projects.c.id).where(projects.c.id == project).with_for_update())
    last = s.db.execute(
        sa.select(ledger.c.seq, ledger.c.digest)
        .where(ledger.c.project_id == project)
        .order_by(ledger.c.seq.desc())
        .limit(1)
    ).first()
    seq, prev = (last.seq + 1, last.digest) if last else (1, ZERO)
    envelope = dict(
        version=1,
        project=str(project),
        seq=seq,
        previous=prev,
        actor=str(s.scope.actor),
        at=datetime.now(UTC).isoformat(),
        kind=kind,
        resource=str(resource),
        body=sha(encode(body)),
    )
    digest = sha(encode(envelope))
    s.add(ledger, seq=seq, digest=digest, payload=envelope)
    return digest


def markdown(case: Body) -> bytes:
    text = [
        "# FLIGHTREC investigation",
        "",
        "Declared potential impact only.",
        "",
        "## Decision",
        case["decision"],
        "",
        "## Dependency paths",
    ]
    text.extend("- " + " → ".join(path) for path in case["impact"]["paths"])
    if case.get("report") and "environment" in case:
        result = case["report"]["result"]
        text.extend(
            ["", "## Evidence", "", f"Analysis {result['analysis']} · {result['correction']}"]
        )
        for signal in result["family"]:
            if "/contract/" in signal["key"]:
                text.append(
                    f"- {signal['key']} · n={signal['n']}/{signal['m']} · "
                    f"effect {signal['effect']} · adjusted p {signal['adjusted']}"
                )
    text += ["", "Raw payloads omitted. Statistical replay uses retained signals only."]
    return "\n".join(text).encode()


def extras(case: Body) -> dict[str, bytes]:
    return {
        "README.md": b"Raw omitted. Verify with a trusted head.\n",
        "samples.ndjson": b"".join(encode(x) + b"\n" for x in case["samples"]),
    }


def manifest_for(head: str, files: dict[str, bytes], case: Body) -> Body:
    return dict(
        version=1,
        head=head,
        omissions=case["omissions"],
        files={k: dict(sha256=sha(v), size=len(v)) for k, v in files.items()},
    )


def pack(s: Store, case: Body) -> bytes:
    entries = s.db.execute(
        sa.select(ledger.c.payload, ledger.c.digest)
        .where(ledger.c.project_id == s.scope.project)
        .order_by(ledger.c.seq)
        .limit(10001)
    ).all()
    if not entries or len(entries) > 10000:
        raise ValueError("ledger size")
    chain = [dict(envelope=x.payload, digest=x.digest) for x in entries]
    files = {
        "chain.json": encode(chain),
        "case.json": encode(case),
        "report.md": markdown(case),
    }
    files.update(extras(case))
    files["manifest.json"] = encode(manifest_for(chain[-1]["digest"], files, case))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    data = buf.getvalue()
    verify(data)
    return data


class Checkpoint(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    project: UUID
    sequence: int = Field(ge=1, le=10000)
    head: str = Field(pattern="^[0-9a-f]{64}$")


def verify(
    raw: bytes,
    anchor: str | None = None,
    replay: bool = False,
    *,
    checkpoint: Checkpoint | None = None,
) -> Body:
    if (
        len(raw) > LIMIT
        or not raw.startswith(b"PK\x03\x04")
        or raw[-22:-18] != b"PK\x05\x06"
        or raw[-2:] != b"\x00\x00"
    ):
        raise ValueError("archive bounds")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = {
            "case.json",
            "chain.json",
            "manifest.json",
            "report.md",
            "README.md",
            "samples.ndjson",
        }
        if len(z.infolist()) != 6 or set(z.namelist()) != names:
            raise ValueError("unexpected members")
        for f in z.infolist():
            if (
                f.orig_filename != f.filename
                or f.compress_type
                or f.flag_bits
                or f.compress_size != f.file_size
                or f.file_size > LIMIT
                or f.external_attr >> 28 == 10
                or f.extra
                or f.comment
            ):
                raise ValueError("unsafe member")
        if (
            z.getinfo("manifest.json").file_size > 2048
            or sum(f.file_size for f in z.infolist()) > LIMIT
        ):
            raise ValueError("oversize")
        files = {k: z.read(k) for k in names}
    manifest = decode(files.pop("manifest.json"))
    case = decode(files["case.json"])
    chain = decode(files["chain.json"])
    if not isinstance(chain, list) or not 1 <= len(chain) <= 10000:
        raise ValueError("chain bounds")
    prev = ZERO
    linked = False
    case_digest = sha(files["case.json"])
    for i, record in enumerate(chain, 1):
        e = record["envelope"]
        if (
            e["version"] != 1
            or e["project"] != case["project"]
            or e["seq"] != i
            or e["previous"] != prev
            or record["digest"] != sha(encode(e))
        ):
            raise ValueError("broken chain")
        if e["kind"] == "export" and e["resource"] == case["incident"]:
            linked = i == len(chain) and e["body"] == case_digest
        prev = record["digest"]
    if checkpoint is not None:
        if (
            anchor is not None
            or str(checkpoint.project) != case["project"]
            or checkpoint.sequence != len(chain)
        ):
            raise ValueError("wrong checkpoint scope")
        anchor = checkpoint.head
    if (
        not linked
        or manifest != manifest_for(prev, files, case)
        or any(files[k] != v for k, v in extras(case).items())
        or files["report.md"] != markdown(case)
        or (anchor is not None and anchor != prev)
    ):
        raise ValueError("integrity mismatch")
    result: Body = dict(
        head=prev, integrity="trusted_head" if anchor else "self_consistent", entries=len(chain)
    )
    if replay:
        if case["report"] is None:
            result["replay"] = "unavailable"
        else:
            r = Report.model_validate_json(encode(case["report"]))
            for window in (r.baseline, r.candidate):
                if (
                    not 1 <= len(window.probes) <= 100
                    or sum(p.planned for p in window.probes.values()) > 1800
                ):
                    raise ValueError("probe count")
                for probe in window.probes.values():
                    if (not 1 <= probe.planned <= 120 and probe.planned != 600) or len(
                        probe.values
                    ) > 48:
                        raise ValueError("invalid replay bounds")
                    for values in probe.values.values():
                        if len(values) > probe.planned or any(
                            type(x) not in (int, bool) or abs(int(x)) > 3600000 for x in values
                        ):
                            raise ValueError("invalid replay value")
            actual = evaluate(
                r.baseline, r.candidate, r.compatibility, r.request.policy, r.look, r.previous
            )
            if actual != r.result or actual.decision.outcome != case["decision"]:
                raise ValueError("replay mismatch")
            result.update(
                replay="partial", scope="retained_signals", decision=actual.decision.outcome
            )
    return result
