# 004 · Credentials and outbound access

Accepted design. Disable providers and external schedules independently. Begin with
opaque references to operator-injected secrets. Resolve only inside the approved worker
adapter. Reject inline keys and URL userinfo. Rotate by replacing the reference binding,
testing with a sentinel and revoking the old credential. Disable jobs on compromise.
An encrypted database store would require a separately managed key and audited migration.

One approved HTTPS host and port initially. Canonicalize and match exact configured
origins, validate TLS, disallow redirects and ambient proxies, check all DNS answers,
reject private, loopback, link-local, reserved, mapped and metadata targets. Enforce
the same policy at connection time via controlled egress to prevent rebinding. Fail
closed without enforcement. Simulator stays in process. Arbitrary URLs would undermine
isolation. Additional origins require operator review, conformance tests and caps.
