# Architecture and responsibility

Phase 1 provides the offline [research kernel](../adrs/008-research.md).
Phase 2 implements [control-plane persistence](../adrs/010-control-plane.md)
and the [configuration API](../api/control-plane.md). Phase 3 implements [durable execution and approval](../adrs/011-execution.md)
with a loopback CLI and simulator-only worker. Phases 4–8 add [analysis and evidence](../adrs/012-analysis-and-evidence.md),
the [dashboard and scheduler](../adrs/013-operations.md) and release evaluation. See [wire contracts](schemas.md) and [ADRs](../adrs/).

## Data flow

1. Same-origin React client or authenticated CLI → FastAPI /api/v1 → project-scoped
   SQLAlchemy repositories → PostgreSQL. The server owns membership checks and policy.
   A typed frontend client uses the versioned API. Clients cannot promote by editing.
2. API or separate scheduler → immutable plan and one job per run, in one transaction.
   Unique project/idempotency and schedule/UTC-slot keys prevent duplicates. Skip overlap
   and missed slots, record gaps, never catch up with an unbounded burst.
3. Worker → leased slot → atomic reservation → simulator or approved adapter → redactor
   → observation commit. Heartbeats renew leases. Fence writes by lease generation.
   Check cancellation before each attempt. Bound connection, read and total time,
   concurrency and response bytes. Retry only transient failures with capped backoff,
   jitter and bounded Retry-After. Include retries in caps. Never retry auth failures.
4. Normalized observations → pure features and contracts → statistics → policy and impact
   → incident and ledger → bounded authorized export → standalone verifier and replay.
   UI receives safe summaries. Analysis never receives scenario labels or credentials.

## Package boundaries and sequencing

Within backend/flightrec, Phase 1 provides domain, probes, simulator, observations,
features, contracts, statistics and benchmark. Keep provider types outside these engines.
Phase 2 introduces api and db with Alembic. Phase 3 adds endpoints and runner. Phase 4
persists decisions. Phase 5 adds impact, incidents, evidence and the full CLI. Phase 6 creates
frontend/src. Phase 7 adds scheduler and deployment profiles. Keep synthetic examples
in examples, benchmark inputs separate from generated results and tests under backend/tests.
No empty services or runtime dependencies are needed to reserve those paths.

## Release experiment

On 4 CPU / 8 GB RAM, exercise 10 endpoints × 3 suites × 100 probes, four calls in flight
maximum. Measure local read p95 under ten concurrent users with 1,000 observations
paginated (target <500 ms excluding provider and export). Kill and resume a worker,
count duplicate slots and missing committed records, verify restored heads in a separate
database. Target zero duplicates or lost commits in recovery, backup RPO 24 h and RTO 2 h.
Record hardware, dataset, duration and storage growth. See the [local measurements and workload deviations](../status/phase-7.md).
