# Release review 2 · local candidate 0.0.0

**Go for local synthetic evaluation. Production and publication remain on
hold.** The owner selected [Apache-2.0](../../LICENSE). This review supersedes
the [first review](phase-8.md) for the new profile. No release tag, push,
publication, paid traffic, real credentials or deployment. The repository
is a working tree without a release commit. See [ADR 014](../adrs/014-release-hardening.md).

## Research gate

The [fresh evaluation](../research/validation-v2.md) used 3,200 primary
and 200 noisy trajectories, 30,069,000 simulated observations in total.
Development-only selection preceded freezing. No exposed seed was reused
for validation. The new opt-in 600-slot profile met the primary synthetic
point gates at ten times the original planned call budget.

| Measure | Fresh result | Target |
|---|---:|---:|
| Harmful precision | 100% | ≥85% |
| Harmful recall | 99.79% | ≥85% |
| Unchanged confirmed units | 0/100 | ≤5% |
| Declared workflow precision | 100% | ≥90% |
| Declared workflow recall | 99.74% | ≥90% |

Five primary changes and seven noisy changes were missed. The synthetic
contract-only comparator had 100% recall on clean trials and 0% on the
noisy classifier changes. The measured graph covers one workflow per probe.
The original 60-slot profile remains weak and unchanged. No live or
equal-budget improvement claim. No production approval of thresholds.

## Commands and checks

Commands use the locked environment in backend unless otherwise indicated.
See the [README](../../README.md) for installation and directory changes.

| Local check | Observed result |
|---|---|
| uv sync --locked --offline, uv lock --check --offline | Resolved 51 packages. No new dependency or lock change |
| Python check.py on CPython 3.12.12 | Ruff checks, formatting and strict mypy passed on 67 files. 156 offline tests passed in 14.90 s |
| uv build --offline --no-build-isolation | Wheel and source archive built |
| Python integration.py | Passed on disposable PostgreSQL 17.12 including process loss, payload removal, isolation and concurrency |
| docker run --rm --network none flightrec-check | CPython 3.12.16, 156 passed in 45.39 s, same lint and type checks |
| Python backend/integration.py --container | 28 passed in 87.98 s, PostgreSQL 17.12 |
| npm run lint, npm run build, npm test -- --maxWorkers=1 | Lint, strict TypeScript, Vite 7.3.8 and 2 tests passed |
| npm audit --audit-level high, pip-audit of locked runtime export | Zero reported vulnerabilities. Python helper unpinned, advisory lookup without hashes |
| python -Im flightrec.benchmark demo, dev and sensitivity | Completed. Earlier development files reproduced byte for byte |
| python -Im flightrec.benchmark.validation dev and heldout | Completed. Fresh holdout took 546.547 seconds. See sealed evidence |
| python -I ../infra/drill.py --scale | Chromium passed in 2.2 minutes, Alembic 0005 and no drift, gate exits 0, 5, 2 |
| ./infra/assurance.ps1 from repository root | Non-root production-profile fixture, PostgreSQL TLS and wrong hostname rejection, restricted login, Origin, token rotation and internal IPv4 network passed |
| Docker Compose config checks | Demo and production with optional profiles passed, one restricted tmpfs per production process |
| Runtime Docker build, read-only offline smoke and Trivy 0.69.3 | UID/GID 10001. [0 high and 0 critical](runtime-scan-r2.json) on OS and Python packages using cached vulnerability data |

The CI image was built from a clean selected source context. Hosted Actions
was not run. Initial Ruff and mypy failures included a shadowed table
variable, missing test import, platform-specific UID check and long lines.
These were corrected and rerun. The first two TLS fixture attempts failed
because unquoted comma-separated mount options were parsed as additional
mounts. Quoting the complete value fixed both templates. The original
[image findings](runtime-scans.json) remain recorded. Trivy warned about
missing Alpine 3.25 EOL data and alternate vendor severities. This scan
excludes lower severities, the host, PostgreSQL and development images.

## Workload and custody

Both runs used 10 endpoints × 3 suites × 100 distinct indexed probes, one
slot per probe, four worker threads. This checks storage and execution.
Use repeated probes for statistical decisions. Windows i5-1235U, 7.69 GiB
usable RAM, application affinity mask 15 (four logical CPUs), Docker
PostgreSQL outside the application affinity limit. Other tests ran concurrently.
100 paginated read requests from ten threads covered 2,500 rows out of 4,080
stored observations. No deployment SLO or controlled whole-host CPU claim.

| Dataset | Slot time | Read p95 | Backup | Restore |
|---|---:|---:|---:|---:|
| [0004](distinct-drill.json) | 110.735 s | 290.10 ms | 1.235 s | 2.359 s |
| [0005](final-r2-drill.json) | 265.937 s | 287.60 ms | 1.891 s | 3.734 s |

The final database grew from 15,521,459 to 25,920,015 bytes. All 3,000
workload rows had unique sample IDs and unique logical slots. Separate
integration tests killed a child worker after a committed sample and a
second reservation, advanced lease expiry and verified all three slots
including the first commit with four attempts and one unknown attempt.
The 30-slot fencing test also verified stale completion rejection.

The final CLI and browser flow captured a separate viewer checkpoint,
matched all 11 ledger entries and reproduced block with partial retained
signals. A token-excluding restore preserved that head. A new export
advanced to 12 entries and replayed block. From backend in the review ZIP

~~~powershell
$dir = "../benchmark/results"
.venv/Scripts/python -Im flightrec.cli replay "$dir/demo-c1121b80-anchored.zip" --checkpoint "$dir/demo-c1121b80-head.json"
~~~

The included checkpoint demonstrates verification only. For trust, capture
it independently under separate custody. Admin withdrawal now removes
sample payloads, contract and feature JSON, and associated replay arrays.
Tests confirmed rejection of restoration writes and unavailable subsequent
replay. PostgreSQL historical tuples, WAL and previous exports need their
own disposal controls.

## Remaining host and owner checks

1. Validate the intended reverse proxy, browser TLS, firewall including
   IPv6 and metadata restrictions, production credentials, secrets and
   production operator access. The isolated test cannot certify a real host.
2. Configure independent checkpoint custody and an encrypted offsite backup
   schedule. Exercise actual recovery and disposal including WAL, downstream
   archives and the withdrawal register. [Defaults](../operations.md) are
   local recommendations. Confirm data-owner retention and incident contacts.
3. Verify Alpine lifecycle and current advisories, review distribution notices,
   confirm the release revision and complete an independent review of project
   isolation and hosted CI. The [traceability matrix](../traceability.md)
   distinguishes local evidence and outstanding production checks.
4. Require separate owner authorization for any deployment, external provider,
   publication or spend. Keep real data disabled until the relevant controls
   are demonstrably in place.

## Final consistency checks

After the workload and retention work, all 520 expanded development predictions
reproduced the original development seal. The CLI also matched the trusted
seven-entry v1 head and reproduced the earlier partial block. This consistency
check used saved evidence and development data. The holdout was not rerun.
