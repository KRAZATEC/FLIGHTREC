"""Explicit operator policy and pinned HTTPS. Never use ambient proxy settings."""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from ipaddress import IPv6Address, ip_address, ip_network
from typing import Protocol

LIMIT = 65536
ROUTE = "/v1/chat/completions"


@dataclass(frozen=True)
class Target:
    host: str
    port: int
    address: str


@dataclass(frozen=True)
class Wire:
    status: int
    body: bytes = field(repr=False)
    retry_after: str = ""


class Transport(Protocol):
    """Trusted injected single-hop transport must dial only target.address with host TLS."""

    def post(
        self,
        target: Target,
        path: str,
        data: bytes,
        secret: str,
        *,
        connect: float,
        read: float,
        total: float,
        limit: int,
    ) -> Wire: ...


@dataclass(frozen=True)
class Policy:
    host: str
    port: int = 443

    def pin(self, url: str, resolve: Callable[[str], Sequence[str]]) -> Target:
        host = self.host
        labels = host.split(".")
        if not (
            1 <= self.port <= 65535
            and len(host) <= 253
            and len(labels) >= 2
            and labels[-1].isalpha()
            and all(
                re.fullmatch("[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part) for part in labels
            )
        ):
            raise ValueError("invalid allowlist")
        origin = "https://" + host + ("" if self.port == 443 else f":{self.port}")
        if url != origin + ROUTE:
            raise ValueError("destination denied")
        answers = resolve(host)
        if not answers or len(answers) > 32:
            raise ValueError("invalid resolution")
        checked = []
        for raw in answers:
            ip = ip_address(raw)
            if (
                "%" in raw
                or not ip.is_global
                or ip.is_multicast
                or ip.is_reserved
                or ip.is_loopback
                or ip.is_link_local
                or ip.is_unspecified
                or str(ip) == "168.63.129.16"
            ):
                raise ValueError("non-public destination")
            if isinstance(ip, IPv6Address) and (
                ip.ipv4_mapped
                or ip.sixtofour
                or ip.teredo
                or ip not in ip_network("2000::/3")
                or ip in ip_network("3fff::/20")
            ):
                raise ValueError("unsupported address")
            checked.append(str(ip))
        return Target(host, self.port, checked[0])


class PinnedHTTPS:
    """Single request on a numeric socket. No DNS fallback, pooling or redirect handler."""

    def post(
        self,
        target: Target,
        path: str,
        data: bytes,
        secret: str,
        *,
        connect: float,
        read: float,
        total: float,
        limit: int,
    ) -> Wire:
        import socket
        import ssl
        import threading
        from contextlib import suppress
        from http.client import HTTPSConnection
        from time import monotonic

        if (
            path != ROUTE
            or Policy(target.host, target.port).pin(
                "https://"
                + target.host
                + ("" if target.port == 443 else f":{target.port}")
                + path,
                lambda _: [target.address],
            )
            != target
        ):
            raise ValueError("invalid target")
        deadline = monotonic() + total
        context = ssl.create_default_context()
        family = socket.AF_INET6 if ":" in target.address else socket.AF_INET
        with socket.socket(family, socket.SOCK_STREAM) as raw:
            raw.settimeout(min(connect, total))
            raw.connect((target.address, target.port))
            with context.wrap_socket(
                raw, server_hostname=target.host, do_handshake_on_connect=False
            ) as tls:

                def terminate() -> None:
                    with suppress(OSError):
                        tls.shutdown(socket.SHUT_RDWR)

                left = deadline - monotonic()
                if left <= 0:
                    raise TimeoutError
                timer = threading.Timer(left, terminate)
                timer.start()
                conn = HTTPSConnection(target.host, target.port, context=context)
                try:
                    tls.do_handshake()
                    tls.settimeout(read)
                    conn.sock = tls
                    conn.request(
                        "POST",
                        path,
                        data,
                        headers={
                            "Authorization": "Bearer " + secret,
                            "Content-Type": "application/json",
                            "Connection": "close",
                        },
                    )
                    with conn.getresponse() as res:
                        content = res.read(limit + 1)
                        if monotonic() > deadline:
                            raise TimeoutError
                        return Wire(res.status, content, res.getheader("Retry-After", "") or "")
                finally:
                    timer.cancel()
                    conn.close()
