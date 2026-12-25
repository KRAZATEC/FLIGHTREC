"""Use in-memory archive fixtures, never touch archive paths."""

import io
import zipfile
from uuid import uuid4

import pytest

from flightrec.cli.commands import CODES
from flightrec.evidence import ZERO, encode, extras, manifest_for, markdown, sha, verify


def test_checkpoint_is_bound_to_project_sequence_and_hash() -> None:
    from uuid import UUID

    from flightrec.evidence import Checkpoint, decode

    raw = bundle()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        project = UUID(decode(z.read("case.json"))["project"])
    reference = Checkpoint(project=project, sequence=1, head=verify(raw)["head"])
    assert verify(raw, checkpoint=reference)["integrity"] == "trusted_head"
    for change in (dict(project=uuid4()), dict(sequence=2), dict(head=ZERO)):
        with pytest.raises(ValueError):
            verify(raw, checkpoint=reference.model_copy(update=change))
    with pytest.raises(ValueError):
        verify(raw, reference.head, checkpoint=reference)


def bundle(change: str = "") -> bytes:
    item = str(uuid4())
    from flightrec.db.repository import Body

    case: Body = dict(
        project=str(uuid4()),
        incident=item,
        decision="warn",
        impact=dict(paths=[]),
        report=None,
        samples=[],
        omissions=["expired"],
    )
    e = dict(
        version=1,
        project=case["project"],
        kind="export",
        resource=item,
        previous=ZERO if change != "link" else "bad",
        seq=2 if change == "seq" else 1,
        body=sha(encode(case)),
    )
    head = sha(encode(e))
    files = {
        "chain.json": encode([dict(envelope=e, digest=head)]),
        "case.json": encode(case),
        "report.md": markdown(case),
        **extras(case),
    }
    files["manifest.json"] = encode(manifest_for(head, files, case))
    if change == "extra":
        files["extra"] = b""
    if change == "path":
        files["../report.md"] = files.pop("report.md")
    if change == "manifest":
        files["manifest.json"] = b" " * 2049
    if change == "byte":
        files["report.md"] += b"."
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for k, v in files.items():
            z.writestr(k, v)
        if change == "duplicate":
            with pytest.warns(UserWarning):
                z.writestr("report.md", "")
    return buf.getvalue()


@pytest.mark.parametrize(
    "change", ["path", "duplicate", "byte", "extra", "link", "seq", "manifest"]
)
def test_reject(change: str) -> None:
    with pytest.raises(ValueError):
        verify(bundle(change))


def test_unanchored_and_gate() -> None:
    raw = bundle()
    info = verify(raw, replay=True)
    assert info["integrity"] == "self_consistent" and info["replay"] == "unavailable"
    assert verify(raw, info["head"])["integrity"] == "trusted_head"
    assert encode({"z": 1, "x": "é"}) == '{"x":"é","z":1}'.encode()
    assert CODES == {"pass": 0, "block": 2, "warn": 5, "inconclusive": 3}
