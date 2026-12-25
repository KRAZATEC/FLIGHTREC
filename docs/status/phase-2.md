# Phase 2 · Persistence, authorization and control plane

**Local acceptance passed. Owner review pending.** 2026-12-24, initial uncommitted
working tree. Stopped before Phase 3. See the [traceability matrix](../traceability.md).

## Delivered

- backend/flightrec/db contains connection policy, scoped SQLAlchemy Core repositories,
  operator provisioning, token access checks and two frozen schema modules.
  backend/alembic.ini and backend/migrations provide transactional PostgreSQL upgrades.
- compose.yaml supplies persistent loopback development PostgreSQL. The separate
  infra/compose.test.yaml and backend/integration.py allocate a unique temporary
  instance for each run, ignoring application settings and cleaning up on exit.
- backend/flightrec/api provides FastAPI routes, typed inputs, restricted projections,
  bounded request handling and structured errors. [OpenAPI](../api/openapi.json)
  covers 27 operations on 18 paths including liveness and readiness.
- New security and integration tests, locked dependencies, Docker check image,
  workflow, [manual setup and rollback](../api/control-plane.md), threat model,
  [ADR 010](../adrs/010-control-plane.md), implementation status and changelog.

## Acceptance evidence

| Gate | Local evidence |
|---|---|
| CTL-01 | PostgreSQL 17.12, fresh migration to 0002, 20 application tables plus Alembic version. Separate 0001 schema seeded with a principal, upgrade and repeat preserved that row. Alembic reported no drift. Committed API records survived a new database connection. |
| CTL-02 | Same controlled content matched across projects. Changed temperature and repetitions produced different digests. Original snapshots remained readable. Duplicate revision conflicts and direct SQL update/delete rejection tested. Ordered probe and contract rows persisted. |
| CTL-03 | Role and object tests cover viewer/editor/admin, revoked and expired grants, inactive membership, archive, parent mismatch, foreign project IDs, credential/token scope and a composite FK violation. |
| CTL-04 | Tested token hashing and one-time return through database and response checks. Synthetic provider sentinel absent from captured application logs, error responses and table contents. Demo or dev credentials did not satisfy production authentication. Tested disabled external settings, missing operator and weak production connection rejection. |
| CTL-05 | Invalid UTF-8, malformed and duplicate JSON, nonfinite numbers, excessive nesting, excessive body length, wrong content type, unknown keys, unsupported adapter, remote reference, invalid limits and cookie-only authentication rejected. |
| CTL-06 | Generated schema equals snapshot, business paths document bearer authentication. Prior tests and both development benchmark hashes unchanged. |

## Validation log

Windows x64, CPython 3.12.12, uv 0.9.2. FastAPI 0.168.4, SQLAlchemy 2.0.59,
Alembic 1.20.1, psycopg 3.3.11 and Uvicorn 0.58.0. Commands are from backend
except Docker build and run from the repository root. Use the [README](../../README.md)
environment and [manual walkthrough](../api/control-plane.md). All listed final checks
exited 0. Tests are the same cases on both platforms.

| Command | Actual result |
|---|---|
| .venv/Scripts/python check.py before implementation | Original 75 passed with new dependencies |
| uv lock --check --offline and uv sync --locked --offline | 51 resolved and audited by uv for installation consistency |
| .venv/Scripts/python check.py | Smoke, Ruff lint/format, strict mypy on 39 files, 89 tests passed in 6.87s |
| .venv/Scripts/python -Im pytest tests/security -q | 14 passed in 1.40s, included in the 89 |
| .venv/Scripts/python integration.py | 21 PostgreSQL integration tests passed |
| docker compose -f ../compose.yaml config --quiet | Development Compose valid |
| .venv/Scripts/python -Im alembic upgrade head | Migrated isolated development database |
| .venv/Scripts/python -Im alembic current | 0002 (head) |
| .venv/Scripts/python -Im alembic check | No new upgrade operations detected |
| .venv/Scripts/python -Im flightrec.api | Generated offline OpenAPI snapshot |
| uv build --offline --no-build-isolation | sdist and wheel built, API and DB modules present. Keep migrations with the checkout. |
| docker build -f .uv-cache/phase2/infra/Dockerfile.check -t flightrec-check .uv-cache/phase2 | Linux check image built from a clean copy of the 50 build inputs |
| docker run --rm --network none flightrec-check | 89 passed in 11.91s, lint, format and mypy clean |
| docker run --rm --network none flightrec-check .venv/bin/python -Im flightrec.benchmark demo | Same nine Phase 1 outcomes |
| .venv/Scripts/python integration.py --container | 21 passed in 5.88s on Linux against a fresh PostgreSQL instance |
| .venv/Scripts/python -Im flightrec.benchmark dev | 22.64s, unchanged SHA-256 925da13ecd96f044f08afc27bbbfc7c9f35d51ef8a65512c8aed523ff3352390 |
| .venv/Scripts/python -Im flightrec.benchmark sensitivity | 118.50s, unchanged SHA-256 d2083d9d1ed6c1548408826bccca7d3c1d8de063c31823e8676b4513a1e64156 |

Generated benchmark evidence is in benchmark/results/phase2.json and phase2-paired.json.
The manual Alembic smoke used an extra flightrec_dev database inside an isolated test
container. Verified operator bootstrap, readiness and authentication through the real
dev factory across reconnect. The ASGI tests use HTTPX in process. No persistent
operator credential or database was left behind.

## Review findings and remaining limits

The first integration invocation exited 1 because elevated pytest could not write
the sandbox's cache. The runner now disables cacheprovider for integration only.
Fixed early lint and typing issues including the explicit schema metadata export.
The Linux build used the same clean-context workaround as earlier phases.
DB containers were temporary. Hosted GitHub Actions was not run.

Token-only access avoids a cookie session boundary. Principal scope is determined
by membership. Project deletion is archival. References are UUIDs with generation
and revocation state. Rotation does not perform a vault operation. Use synthetic data
only. Pattern-based filtering cannot recognize all secrets. No live provider, secret
resolution, production TLS deployment, backups, restore, release scans or browser
authentication was tested. These are outside this local gate. Do not infer production
readiness or improved detection from the control-plane checks.

Before further work review the schema, permissions and reference lifecycle. Provider
choice, permitted hosts, separate egress enforcement and spending authorization
remain unresolved for any future live operation. No Phase 3 work initiated.
