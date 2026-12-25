# Phase 7 · Local operational review

See [operator procedures](../operations.md), [design](../adrs/013-operations.md),
[measured drill](scaled-drill.json) and [release checks](phase-8.md).

## Scheduling and controls

- OPS-01. Two concurrent ticks enqueued a single job. A subsequent tick
  created zero. A viewer could not disable the schedule. An authorized
  disable before execution stopped the queued job with schedule_expired.
  Only synthetic jobs are supported. A missed interval is skipped. No
  automated promotion or unattended external access.
- OPS-02. The [CI example](../../examples/ci/gate.yml) consumes a scoped
  secret and writes a local summary. The drill exercised pass 0, warning 5
  and block 2. API cancellation and CLI mapping cover incomplete evidence
  (3). Hosted Actions and secret delivery were not exercised.
- OPS-03/04. Both Compose templates passed config --quiet with synthetic
  configuration. Production requires verified TLS and a dedicated database.
  Only dev and demo accept a single allowlisted local browser Origin on
  writes. The production proxy must validate and strip Origin. Readiness
  checks the migration and operator grant. Metrics include queue, leases,
  attempts, eligibility, budget and active baselines. A dedicated ledger
  failure counter and a production alerting drill remain open.
- OPS-05. The viewer withdrawal request returned 403. After authorized
  withdrawal, sample reads returned 404 and a fresh export reported
  unavailable replay. The 30-day read limit leaves immutable metadata
  on disk. It cannot recall older archives or backups.
- OPS-06/07. The disposable backup and workload below ran locally.
  See the release review for container findings and dependencies.

## Load, recovery and restore

The clean source copy used Windows on an i5-1235U with 10 physical cores,
12 logical CPUs and 7.69 GiB usable memory. PostgreSQL 17.12 ran in Docker.
From backend, run the [README](../../README.md) drill with --scale.
It creates synthetic data and starts four worker threads for the load.

| Measurement | Local result |
|---|---:|
| Endpoint count × suites × repetitions | 10 × 3 × 100 |
| Additional slots and elapsed time | 3,000 in 870.718 s |
| Database size before and after load | 15,627,955 → 28,153,523 bytes |
| Stored samples including demo | 4,080 |
| Paginated reads, concurrency | 100, 10 threads, six 25-row pages of one run |
| Read p95 | 485.49 ms |
| Backup and isolated restore | 1.328 s and 2.625 s |

The initial 1,080-sample run with competing builds and benchmarking took
979.83 ms at p95, above 500 ms. Backup and restore took 7.719 s and 7.390 s.
The scaled run used 100 repetitions of one probe per suite. The exact target
of 100 distinct probes and controlled four-CPU hardware remains unverified.
These timings cannot establish production service levels.

In the lease recovery test, 30 slots finished after 31 attempts with one
unknown charge. No duplicate committed slot was observed. This simulated
lease loss separately from the load test. There was no host crash exercise.
The scaled pg_dump excluded API token rows. The initial ledger head survived
restore to an empty database. A new export advanced the head, verified as
self-consistent and replayed block from retained signals. Recovery of real
credentials, encrypted offsite backups, a 24-hour RPO and two-hour RTO still
require a deployment exercise.
