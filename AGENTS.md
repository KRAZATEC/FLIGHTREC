# FLIGHTREC engineering rules

Read both files under docs/spec/ and docs/implementation-status.md before changing scope.
Use the blueprint for semantics and the phase guide for gates. Work only on the authorized
phase. Stop for review with command outputs, failures, omissions and outstanding decisions.

- Keep Python in backend/flightrec. Use typed immutable revisions, explicit states, UTC,
  strict finite JSON and pure domain functions. Inject I/O at boundaries. Keep API, worker
  and scheduler in the same package. Add modules only when their phase implements them.
- Use synthetic data. Default tests must work offline. No provider calls, spend, deployment,
  publication or push without explicit authorization. Never put credentials in artifacts.
- Deny by default. Check project and role on every resource. Bound untrusted inputs, deny
  remote references and arbitrary egress, escape output and never execute model tools.
- Follow README setup. Run locked sync, check.py and the build before handoff. Add negative
  tests with each boundary. Test migrations and concurrency on disposable PostgreSQL.
- Review new dependencies and lock changes. Update ADRs, traceability, phase report and
  changelog. Preserve evidence of failed checks. Never infer hidden model changes.
