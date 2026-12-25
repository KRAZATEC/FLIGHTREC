# Phase 3 · Execution and approved baselines

2026-12-24. Local implementation and self-review. Owner review pending.
Stopped before Phase 4. See [RUN traceability](../traceability.md),
[execution walkthrough](../api/execution.md) and [ADR 011](../adrs/011-execution.md).

## Demo and recovery evidence

A disposable PostgreSQL 17.12 instance hosted the synthetic demo. The real loopback
Uvicorn API, CLI start/status/wait/cancel and separate simulator worker ran with the
demo profile. The three-probe development suite produced 60 eligible observations
per probe in 24.69 seconds of worker time, 180/200 calls and 1,560/250,000 simulator
tokens. No unknown usage in this run. No monetary estimate.

| Record | UUID |
|---|---|
| Project | 0fd2a701-7789-4e82-bfd2-428f4a8824d2 |
| Baseline run | 0b05e58c-b1d8-4ed1-8558-6b70bbcc4d61 |
| Plan | 130872d7-8540-4ac1-a1a4-2731f0238738 |
| Explicitly approved synthetic snapshot | 39e7bb8d-7a97-4037-bcf0-0adc86279446 |

Local artifacts under benchmark/results are ignored by Git. phase3-demo.json contains
the result. phase3-demo.dump is a PostgreSQL custom archive excluding token rows.
Restoration into a separate empty database using pg_restore --no-owner -e returned
the same approved snapshot and run, 180 observations and zero tokens. Both disposable
databases were removed. The archive contains synthetic data and no usable login.
It is for isolated inspection. Do not restore over an existing service.

The independent Windows recovery test interrupted run
b88edfec-a5c9-4bd3-b6f2-b3ddc2bcffd0 after one committed slot and a second
reservation. It closed pooled connections, forced lease expiry and reclaimed the
job. The stale completion was refused. All 30 unique slots survived, with 31
attempts, 570 known tokens plus 813 reserved for one unknown attempt. The test
simulates loss at the transaction boundary. It does not kill an OS process.
An independent concurrency test admitted one of two simultaneous reservations
and stopped a retry at the token cap. A rate limit with one permitted call ended
budget_exhausted at 813 reserved. Three timeouts ended failed at 2,439 reserved.
Pre-dispatch cancellation used zero. A mocked success followed by 401 ended partial.
Malformed successful content failed its schema. Transport failures were excluded.

## Commands and results

Windows x64, CPython 3.12.12, uv 0.9.2. From backend after [setup](../../README.md).
Final successful commands exited 0. Counts overlap across platforms and suites.

| Command | Actual evidence |
|---|---|
| uv sync --locked --offline and uv lock --check --offline | 51 packages resolved, no dependency additions |
| .venv/Scripts/python -Im flightrec.api > ../docs/api/openapi.json | Snapshot matched application schema |
| .venv/Scripts/python check.py | Smoke, lint, format and strict mypy passed on 52 files. 135 tests passed in 18.07s |
| .venv/Scripts/python -Im pytest tests/security -q | 60 passed in 4.53s, included above |
| .venv/Scripts/python integration.py | 26 passed in 47.23s including fresh, 0001 through 0002 to 0003 and repeat upgrades |
| .venv/Scripts/python -Im alembic upgrade head, current, check | Demo database at 0003 (head), no new upgrade operations detected |
| .venv/Scripts/python -I ../benchmark/results/smoke3.py | Local temporary harness for demo and restore described above. Use the walkthrough for a fresh manual run |
| uv build --offline --no-build-isolation | Wheel and sdist built. Inspected wheel for runner, CLI, endpoints and v3. Migrations stay with checkout |
| docker build -f .uv-cache/phase3/infra/Dockerfile.check -t flightrec-check .uv-cache/phase3 | From root using a clean copy of 63 build inputs |
| docker run --rm --network none flightrec-check | Linux offline checks and 135 tests passed |
| docker run --rm --network none flightrec-check .venv/bin/python -Im flightrec.benchmark demo | Nine original demo outcomes reproduced |
| .venv/Scripts/python integration.py --container | 26 passed in 23.93s on Linux before the CLI-only port and error-exit adjustment |
| .venv/Scripts/python -Im flightrec.benchmark dev | 20.81s, phase3.json SHA-256 925da13ecd96f044f08afc27bbbfc7c9f35d51ef8a65512c8aed523ff3352390 |
| .venv/Scripts/python -Im flightrec.benchmark sensitivity | 162.60s, phase3-paired.json SHA-256 d2083d9d1ed6c1548408826bccca7d3c1d8de063c31823e8676b4513a1e64156 |

Both development hashes match Phase 2. Prior [sensitivity limitations](phase-1-sensitivity.md)
remain. No calibration or held-out data accessed.

## Failures, decisions and limits

- Fixed lint and typing failures around lease naming, SQL scalar types, test SQL
  and a rejected wildcard-IP fixture. Windows denied pytest temporary directory
  access and a retry hit cache permissions. CLI unit inputs now use an in-memory
  file. The separate loopback smoke exercised real files. Port 8000 was occupied.
  Added a loopback port option and used a free port. Fixed a final CLI newline
  formatting failure seen on Windows and Linux.
- No live provider smoke, paid traffic, scheduler, hosted CI or deployment.
  The chat adapter and TLS dialing path use injected mocks for validation.
  No live provider approval, host, secret backend, provider-specific token bound
  or pricing configured. DNS and credential lookup deadlines require operator
  controls before external enablement. Repeated provider billing remains possible
  after interruption. Limits are per-run with separate queue and concurrency caps.
- Starter review limits are 30 eligible per probe, 80 percent coverage and up to
  30 days from run creation. Confirm these defaults before operational use.
  Raw labels, tool names and arguments are omitted. Future analyses must honor
  those omissions. No statistical gate, automatic promotion or hidden-model claim.
