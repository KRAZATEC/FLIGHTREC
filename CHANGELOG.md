# Changelog

## Unreleased · Production acceptance

- Added an interactive README with synthetic decision exercises, dashboard views and a sampling comparison.
- Enabled manual GitHub Actions runs alongside push and pull request checks. Both jobs passed on the initial private push.

- Added tested Nginx HTTPS proxy, distinct migration settings, encrypted backup and quarantine restore scripts.
- Verified expiry at the 30-day boundary, corruption rejection and retention after restore.
- See [external gates](docs/status/production-acceptance.md) and [ADR 015](docs/adrs/015-production-acceptance.md).

## Unreleased · Release review 2

- Added simulator-only sensitivity-v2, fresh holdout and indexed probe workloads.
- Added scoped checkpoints, hard worker loss and TLS isolation tests.
- Added migration 0005 for audited payload removal and baseline revocation.
- Fixed Compose temporary filesystem options. Adopted Apache-2.0.
- See [verification and limits](docs/status/release-2.md).

## Unreleased · Phases 4–8

- Pinned patched Alpine runtime and check images, denied database query overrides
  and restricted local browser origins to demo and development writes.
- Added pinned comparisons, confirmation windows and strict gate decisions.
- Added graph revision, incident lifecycle, ledger, bounded evidence and retained replay.
- Added the dashboard, command-line workflow, synthetic scheduler, operations
  metrics, visibility expiry and migration 0004.
- Added clean-demo, browser, workload, recovery and held-out evaluation evidence.
  Recall targets were missed. Production release remains blocked.

## Phase 3

- Added PostgreSQL migration 0003, leased jobs, attempt budgets, safe sample
  projections, scoped execution routes and a local CLI.
- Added isolated simulation, a mock-tested chat adapter with pinned HTTPS
  transport, immutable snapshots and explicit administrator approval.
- Added recovery, concurrency, authorization, redaction and compatibility tests.

## Phase 2

- Added PostgreSQL development and isolated test services, two Alembic migrations,
  scoped SQLAlchemy repositories and role-based FastAPI control resources.
- Added local operator provisioning, expiring project tokens, rotation and revocation,
  immutable configuration history, audit events and reference-only credentials.
- Added OpenAPI snapshot verification and disposable PostgreSQL tests to CI.

## Phase 1 sensitivity review

- Added an optional fixed-size sensitivity profile, paired replay, threshold and sample
  size comparisons, repeated-failure diagnostics and development-only noisy controls.
- Retained the original experiment and all existing gate thresholds by default.

## Phase 1

- Added versioned offline fixtures, strict declarative validation, in-memory simulation,
  statistical comparisons, deterministic policy examples and development benchmark.
- Recorded measured comparator results, including weak-change misses. No holdout used.

## Phase 0

- Established a locked Python package, offline configuration smoke check, unit tests
  and container-based validation workflow.
- Recorded the architecture, security model, research plan and decision gates.
  No application features or measured benchmark results.
