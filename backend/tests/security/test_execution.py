"""No DNS lookup, outbound connection or real key."""

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest

from flightrec.contracts import evaluate
from flightrec.domain import Plan
from flightrec.endpoints.chat import Chat
from flightrec.endpoints.egress import LIMIT, ROUTE, Policy, Target, Wire
from flightrec.probes import load

HOST = "api.example.org"
URL = "https://" + HOST + ROUTE
POLICY = Policy(HOST)
PLAN = Plan(
    id=uuid4(),
    at=datetime.now(UTC),
    suite=load(Path(__file__).resolve().parents[3] / "examples/suites/dev.yaml"),
)
PROBE = PLAN.suite.probes[0]


@pytest.mark.parametrize(
    "addr",
    [
        "127.1",
        "0x7f000001",
        "0177.0.0.1",
        "2130706433",
        "0.0.0.0",  # noqa: S104 - rejected resolver answer
        "127.0.0.1",
        "10.0.0.1",
        "100.64.0.1",
        "169.254.169.254",
        "168.63.129.16",
        "224.0.0.1",
        "192.0.2.1",
        "::",
        "::1",
        "fc00::1",
        "fe80::1%eth0",
        "::ffff:127.0.0.1",
        "64:ff9b::7f00:1",
        "2002:7f00:1::",
        "2001:db8::1",
        "ff02::1",
    ],
)
def test_mixed_answers(addr: str) -> None:
    with pytest.raises(ValueError):
        POLICY.pin(URL, lambda _: ["8.8.8.8", addr])


@pytest.mark.parametrize(
    "origin",
    [
        "http://api.example.org",
        "https://api.example.org@localhost",
        "https://api.example.org:8443",
        "https://api.example.org.",
        "https://api.example.org.evil",
        "https://api.example.org%2f",
        "https://api.example.org#",
        "https://127.1",
        "https://[::1]",
        "https://api.example.org?",
        "https://api.example.org\\evil",
    ],
)
def test_origin(origin: str) -> None:
    with pytest.raises(ValueError):
        POLICY.pin(origin + ROUTE, lambda _: pytest.fail("resolved"))


def test_rebinding_and_redirection() -> None:
    transport = Mock()
    transport.post.return_value = Wire(307, b"hidden")
    resolver = Mock(side_effect=[["8.8.8.8"], ["127.0.0.1"]])
    secret = Mock(return_value="fixture")
    chat = Chat(POLICY, URL, resolver, transport, secret, "fake", 0)
    response = chat.invoke(PLAN, PROBE, 0)
    assert response.reason == "redirect" and not response.retryable
    assert transport.post.call_args.args[0] == Target(HOST, 443, "8.8.8.8")
    assert transport.post.call_args.kwargs == dict(connect=3, read=8, total=15, limit=LIMIT)
    assert chat.invoke(PLAN, PROBE, 1).reason == "policy_denied"
    secret.assert_called_once()
    transport.post.assert_called_once()


@pytest.mark.parametrize(
    ("wire", "status", "retry"),
    [
        (Wire(401, b"fixture"), "provider_error", False),
        (Wire(429, b"", "5"), "rate_limited", True),
        (Wire(429, b"", "90"), "rate_limited", False),
        (Wire(200, b"bad"), "invalid_response", False),
        (Wire(200, b" " * (LIMIT + 1)), "invalid_response", False),
        (TimeoutError("fixture"), "timeout", True),
        (OSError("fixture"), "transport_error", True),
    ],
)
def test_errors(wire: Wire | Exception, status: str, retry: bool) -> None:
    transport = Mock()
    transport.post.side_effect = [wire]
    chat = Chat(POLICY, URL, lambda _: ["8.8.8.8"], transport, lambda: "fixture", "fake", 0)
    response = chat.invoke(PLAN, PROBE, 0)
    assert response.sample.status == status and response.retryable == retry
    assert "fixture" not in repr(response) + repr(chat)
    assert evaluate(PROBE.contracts[0], response.sample).status == "not_applicable"


def test_tool_as_data() -> None:
    transport = Mock()
    transport.post.return_value = Wire(
        200,
        b'{"choices":[{"finish_reason":"tool_calls","message":{"tool_calls":[{"function":{"name":"untrusted","arguments":"{}"}}]}}]}',
    )
    chat = Chat(POLICY, URL, lambda _: ["8.8.8.8"], transport, lambda: "fixture", "fake", 0)
    support = next(p for p in PLAN.suite.probes if p.name == "support")
    s = chat.invoke(PLAN, support, 0).sample
    assert s.eligible and s.tokens is None and s.tool == "untrusted"
    assert any(evaluate(c, s).status == "fail" for c in support.contracts)
    transport.post.assert_called_once()


def test_numeric_tls_dial(monkeypatch: pytest.MonkeyPatch) -> None:
    from unittest.mock import MagicMock

    from flightrec.endpoints.egress import PinnedHTTPS

    sock, context, conn = MagicMock(), MagicMock(), MagicMock()
    monkeypatch.setattr("socket.socket", sock)
    monkeypatch.setattr("ssl.create_default_context", lambda: context)
    monkeypatch.setattr("http.client.HTTPSConnection", conn)
    response = conn.return_value.getresponse.return_value.__enter__.return_value
    response.status = 302
    response.read.return_value = b""
    response.getheader.return_value = ""
    wire = PinnedHTTPS().post(
        Target(HOST, 443, "8.8.8.8"),
        ROUTE,
        b"{}",
        "fixture",
        connect=3,
        read=8,
        total=15,
        limit=LIMIT,
    )
    assert wire.status == 302
    sock.return_value.__enter__.return_value.connect.assert_called_once_with(("8.8.8.8", 443))
    assert context.wrap_socket.call_args.kwargs["server_hostname"] == HOST
    conn.return_value.request.assert_called_once()
    response.read.assert_called_once_with(LIMIT + 1)


@pytest.mark.parametrize("action", ["start", "wait", "status", "cancel"])
def test_cli(action: str, monkeypatch: pytest.MonkeyPatch) -> None:
    from flightrec.cli import __main__ as cli
    from flightrec.runner import Progress, Start, Status

    project, run = uuid4(), uuid4()
    spec = Start(
        endpoint_revision_id=uuid4(),
        suite_revision_id=uuid4(),
        kind="candidate",
        idempotency_key="fixture-01",
        call_cap=1,
        token_cap=2000,
    )
    from unittest.mock import mock_open

    path = Path("input.json")
    monkeypatch.setattr(Path, "open", mock_open(read_data=spec.model_dump_json().encode()))
    monkeypatch.setattr(
        "sys.argv",
        ["cli", "run", action, str(project), str(path if action == "start" else run)],
    )
    status = Status(
        id=run,
        plan_id=uuid4(),
        state="completed",
        kind="candidate",
        progress=Progress(total=1),
        call_cap=1,
        token_cap=2000,
        token_bound=800,
    )
    transport = Mock(return_value=status)
    monkeypatch.setattr(cli, "request", transport)
    assert cli.main() == 0
    url, body, _, port = transport.call_args.args
    assert port == 8000
    assert url == f"/api/v1/projects/{project}/runs" + (
        "" if action == "start" else "/" + str(run)
    ) + ("/cancel" if action == "cancel" else "")
    assert body == (
        spec.model_dump_json() if action == "start" else "{}" if action == "cancel" else None
    )
