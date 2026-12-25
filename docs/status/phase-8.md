# Phase 8 · Original release review

Historical results. See the [updated release decision](release-2.md).

**NO-GO for production, public release and sensitivity claims.** Local synthetic
evaluation can proceed. This is a self-review of the 0.0.0 working tree.
No release commit, tag, distribution license or deployment has been approved.

## REL-01 · Reproduce and inspect

Follow the [clean setup](../../README.md). Local verification used a fresh
source-only directory from the working tree with a shared package cache
and installed Chromium. No clean Git clone was possible without a commit.
The clean run completed before the final Origin, database URL and image
hardening. See [recorded results and IDs](scaled-drill.json). The three
synthetic workflows use extraction, tool selection and classification.
The CLI returned pass for unchanged, warn for wording and block for mixed.
The real Chromium flow also approved a new baseline, inspected a critical
result, exported evidence and checked viewer and invalid-session behavior.

The local handoff ZIP is in benchmark/results/release. From backend run

~~~powershell
$case = "../benchmark/results/release/demo-29aebe14.zip"
.venv/Scripts/python -Im flightrec.cli verify $case --head 7b496f34bebe5c3be1949c45c5dd26c4b926cab3f87c0e8fba0d52a75e7f819c
.venv/Scripts/python -Im flightrec.cli replay $case
~~~

The separate verifier matched seven entries and returned trusted_head for
that supplied digest. Replay returned self_consistent, partial, retained_signals
and block. This checkpoint was captured by the same drill. Authentication of
origin requires an independently retained head. Raw replies are unavailable.
New demos generate fresh IDs and heads. Use their own drill.json for checks.

## REL-02 · Frozen experiment

| Outcome | Measured | Provisional target |
|---|---:|---:|
| Full harmful precision | 100% | ≥85% |
| Harmful recall | 63.83% | ≥85% |
| Workflow recall | 63.15% | ≥90% |
| Workflow precision | 100% | ≥90% |
| Confirmed unchanged units | 0/100 | ≤5% |
| Covered trajectories | 2,800/3,200 | 400 abstentions |

The full detector missed 868 harmful trajectories. Only 1/800 at 5%
injection was confirmed. See [all comparators, intervals, delays, costs and
limitations](../research/heldout.md). The split is retired. Further detector
changes require selection on development data and a new independent evaluation.
No hidden endpoint attribution or equivalence claim follows from this study.

## REL-03/04 · Test matrix

| Local command or exercise | Result |
|---|---|
| uv sync --locked --offline and uv lock --check --offline | 51 packages resolved |
| Python 3.12.12 check.py on Windows | Ruff lint and format, strict mypy on 62 files, 146 passed in 6.27 s |
| uv build --offline --no-build-isolation | Wheel and source distribution built |
| Python integration.py on PostgreSQL 17.12 | 27 passed in 54.70 s including migration, concurrency, withdrawal and schedule cancellation |
| npm ci, npm run lint, npm run build | Passed including strict TypeScript and Vite 7.3.8 |
| npm test -- --maxWorkers=1 | 2 passed |
| Playwright Chromium | Initial 1 passed in 2 minutes, clean repeat exit 0 |
| npm audit --audit-level high | 0 vulnerabilities reported |
| pip-audit on uv runtime export | No known vulnerabilities reported, helper unpinned, hashes omitted for advisory lookup |
| CLI and API gate | Subprocess exits 0, 5, 2 and API inconclusive |
| Workload and restore | [Measurements and deviations](phase-7.md), no SLO claim |

Checks initially failed during schema transition (three failures while moving
to 0004), replay ordering and a deprecated HTTP test client. A clean migration
rerun, deterministic sorting before Holm and a direct Origin policy test
resolved those checks. Lint and type errors were corrected before reruns.
No warning filters were relaxed. An initial elevated source enumeration
failed Git ownership checks. Source selection was repeated as the workspace
user. The clean npm install warned about esbuild scripts. The build passed.
Hosted CI was not run.

The Linux container integration command also completed all 27 tests in
33.80 s on PostgreSQL 17.12. A local source pattern check on the 145
selected files found no long literal bearer, common provider token or
private key signatures. This limited check cannot rule out all secrets.

A hash comparison against the frozen evaluation found changes in ten
application files under analysis, api, db, evidence, incidents, operations
and runner. The benchmark, simulator, statistical kernel, protocol, fixture
and lock hashes matched. The held-out metrics cover the frozen experiment
only. The working tree has no immutable snapshot of all pre-review app files.

## REL-05–07 · Outstanding release checklist

- [ ] **High**. Validate production TLS, proxy Origin checks, protected
  credentials, restricted egress, database grants, backup encryption and
  restore in the approved environment. Local tests cover configuration,
  revocation, isolation, unsafe input, adapters, quotas and evidence tampering.
  No live provider test or exhaustive independent route audit.
- [ ] **High for sensitive data**. Resolve deletion and backup obligations.
  Withdrawal and expiry restrict visibility. Numeric metadata remains stored.
  Require independent evidence checkpoints before relying on provenance.
- [ ] **Reliability**. Meet the research targets on fresh data, exercise
  the exact workload, hard worker termination and operator recovery. Review
  mapping accuracy, unsupported signals and Chromium-only coverage.
- [ ] **Ownership**. Confirm license, notices and disclosure contact, choose
  an immutable release revision and review [open decisions](../adrs/007-release.md).
  Review [traceability](../traceability.md) and [operations](../operations.md).
  Separately authorize any provider access, cost, deployment or publication.

## Image checks

[Scan results](runtime-scans.json) preserve all three runtime image IDs.
Trivy 0.69.3 flagged 9 critical and 139 high package findings on Debian
12.13. Alpine 3.25.1 initially had four high findings across BusyBox and
SQLite. Patching to 1.38.0-r13 and 3.54.1-r1 respectively reduced the
reported high and critical counts to zero. The final offline image scan
used --scanners vuln --severity HIGH,CRITICAL --exit-code 1 on a local
docker save archive and exited 0. The first offline retry mounted the
wrong database path. Correcting the cache mount allowed both Alpine scans.
Trivy warned that Alpine 3.25 was absent from its EOL list and used some
alternate vendor severities. Recheck lifecycle and current advisories before
shipment. Only the application runtime was scanned. Lower severities,
development tools, database image and host infrastructure remain unassessed.

The read-only runtime started without networking or capabilities and loaded
the API, worker, NumPy and psycopg. Linux check image on Python 3.12.16
built both distributions and passed Ruff, mypy and 146 tests in 12.11 s
with networking disabled. The [CI workflow](../../.github/workflows/ci.yml)
now requires the pinned scanner even when the host lacks scanning tools.

## Post-hardening confirmation

The [final local drill](final-drill.json) ran on Windows with the updated
API. Alembic reported 0004 (head) and no new upgrade operations. Chromium
passed in 55.1 seconds. All six simulator runs completed, the CLI returned
the expected three outcomes, and both CLI and browser exports replayed
block with partial coverage. The final unscaled 1,080-sample read p95 was
381.14 ms. The isolated restore preserved the recorded head. See the
earlier scaled drill for the larger workload. The scaled run was not repeated
after hardening.
