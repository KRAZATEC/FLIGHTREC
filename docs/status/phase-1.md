# Phase 1 · Offline simulator and research kernel

**Implemented, tested and self-reviewed on 2026-12-24. Stopped before Phase 2.**
The six Phase 1 engineering checks have local evidence. Development results challenge
the research hypothesis. There is no evidence of superior sensitivity over contract-only
testing on these fixtures. No calibration or held-out runs.

## Reproduction and changes

Use [README](../../README.md) from a clean source tree. The initial project was
an uncommitted Phase 0 working tree. Changes remain local and uncommitted.
The implementation adds domain, probes, simulator, observations, contracts, features,
statistics and benchmark under backend/flightrec, tests/unit/test_kernel.py,
[development suite](../../examples/suites/dev.yaml), [oracle](../../benchmark/scenarios/dev-oracle.json)
and [aggregate results](../research/dev-summary.json). Updated the lock and project
configuration, Docker build inputs, CI, ignores, architecture, security, protocol,
traceability, changelog and implementation status. See [ADR 008](../adrs/008-research.md).

## Measurements

320 independently seeded synthetic trajectories (0–319), 32 cells × 10 each.
Fresh baseline plus four ordered windows, three probes × 60 planned slots each.
Sparse controls have 10 observed slots per candidate probe. 282,000 simulated
observations, 2,304,499 known **proxy** output tokens, 15,862 slots without usage.
No real provider calls or billing measurements. No adapters, DB or network required.

| Method | TP | FP | FN | TN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Confirmed statistical contracts | 156 | 0 | 84 | 80 | 1.000 | .650 | .788 |
| Contract-only | 239 | 0 | 1 | 80 | 1.000 | .996 | .998 |
| Exact output | 239 | 10 | 1 | 70 | .960 | .996 | .978 |
| Practical feature thresholds | 119 | 20 | 121 | 60 | .856 | .496 | .628 |
| Corrected features only | 118 | 20 | 122 | 60 | .855 | .492 | .624 |
| Separate W1 release policy | 172 | 0 | 68 | 80 | 1.000 | .717 | .835 |

Rows score binary harmful alarms across 240 harmful and 80 other trajectories.
All methods use the same samples. Statistical monitoring requires a matched decline
on one contract across W1/W2 or W3/W4. Release evaluates W1 once, including critical
omissions. Generic comparator warnings count as positive predictions. The 40 abstaining
controls count as no alarm in the confusion table, never as a policy pass.
Coverage 280/320. Ten trajectories each for timeout, rate limit, sparse samples and
changed revision were inconclusive. W1 released 88 pass decisions, 20 warnings,
40 inconclusive and 172 blocks including 60 critical. Warnings were paraphrase and
latency. All 10 unchanged trajectories passed.

| Harmful injection probability | Confirmed / attempted | Interpretation |
|---|---:|---|
| 5% | 0/80 | Below the 10 percentage point practical threshold in expectation |
| 20% | 76/80 | Missed two malformed, one wrong-tool and one mixed trajectory |
| 50% | 80/80 | All detected under these controlled conditions |

For the full statistical detector, 143 confirmations came one window after onset,
13 came three windows later, and 84 misses were censored at W4. No false confirmations
in 10 unchanged trajectories (40 windows). Wilson 95% interval per independent
trajectory 0–27.75%. This small sample cannot establish a 5% upper bound.
Paired stratified bootstrap 95% intervals were 63.33–66.25% for recall and
77.55–79.70% for F1. The precision interval collapses to 100% because the fixtures
produced no false positives. See JSON for all intervals and pairwise differences.

The contract-only comparator benefits from clean baseline contracts and persistent
injections. This design does not estimate performance on naturally noisy endpoints.
The provisional held-out recall goal is 85%. Development recall is below it.
Thresholds were unchanged. Review whether low-rate deterministic failures require
an explicit critical rule and whether future development fixtures should include
nonzero baseline failures. Keep future held-out data sealed.

## Demo and review

At 100% injection the unchanged example passed with 60/60 eligible on each probe.
Omitting invoice currency blocked immediately. The required-field rate fell from
60/60 to 0/60, a −100 percentage point difference (Newcombe 95% interval −100 to
−91.49 points, Holm adjusted p about 1.45e−34). The critical rule does not depend on
that p-value. Wrong tool and wrong allowed label blocked on their own contracts.
Harmless wording warned on length only. Latency doubled and warned operationally.
Timeout had 0/60 eligible, sparse 10/60 and changed revision 60/60 but incompatible.
All three abstained. Case 50 illustrates a different question. Its 5% omission regime
triggered a W1 critical block without confirmed population drift.

## Actual checks

Windows x64, Intel64 Family 6 Model 154, 12 logical processors reported. CPython
3.12.12, uv 0.9.2, NumPy 2.5.5, jsonschema 4.26.0, Pydantic 2.14.4, PyYAML 6.0.5.
Commands from backend use README environment variables. For the fresh check set
`$env:UV_PROJECT_ENVIRONMENT='.venv-phase1'`. Docker commands run from root.
Build dependencies downloaded once. Windows builds used a clean source copy at
.uv-cache/phase1 containing .dockerignore, .env.example, infra/Dockerfile.check,
backend sources/lock/tests, examples/suites and benchmark/scenarios, excluding caches.

| Command | Exit | Evidence |
|---|---:|---|
| .venv/Scripts/python check.py before changes | 0 | Original 10 tests passed |
| uv lock --check --offline | 0 | 31 packages resolved |
| uv sync --locked --offline | 0 | Existing and fresh environment |
| .venv-phase1/Scripts/python check.py | 0 | Smoke, Ruff lint and format, strict mypy clean on 16 files, 64 passed in 8.88s |
| .venv/Scripts/python -Im pytest tests/unit -q | 0 | 64 passed in 13.57s |
| uv build --offline --no-build-isolation | 0 | Source distribution and wheel |
| .venv/Scripts/python -Im flightrec.benchmark demo | 0 | Nine controlled outcomes |
| .venv-phase1/Scripts/python -Im flightrec.benchmark demo --json | 0 | benchmark/results/demo.json |
| .venv/Scripts/python -Im flightrec.benchmark dev | 0 | benchmark/results/dev.json, 70.87 s |
| .venv-phase1/Scripts/python -Im flightrec.benchmark dev | 0 | benchmark/results/verified.json, 93.99 s |
| .venv-phase1/Scripts/python -Im flightrec.benchmark case 50 | 0 | All four window digests and release digest matched row 50 |
| .venv/Scripts/python -Im flightrec.benchmark case 320 | 4 | Expected invalid development index |
| docker build -f .uv-cache/phase1/infra/Dockerfile.check -t flightrec-check .uv-cache/phase1 | 0 | Linux image |
| docker run --rm --network none flightrec-check | 0 | 64 passed in 6.98s, lint/types/format clean |
| docker run --rm --network none flightrec-check .venv/bin/python -Im flightrec.benchmark demo | 0 | Same nine outcomes |

Two separate Windows installations produced identical JSON bytes including line ending,
SHA-256 `925da13ecd96f044f08afc27bbbfc7c9f35d51ef8a65512c8aed523ff3352390`.
Timings include concurrent local work. Generated results are ignored. The checked-in
source tree includes only summary metrics without trajectory rows.

Earlier lint/type issues were corrected. Initial pytest returned 1 with 49 passes
and 14 temp-directory setup errors. An elevated rerun also hit a cache permission
error. Parsing hostile byte fixtures in memory removed the dependency. End-to-end
tests still load the actual suite from disk. Review found floating-point roundoff
outside the rate-difference boundary. Exact Wilson endpoints and regression tests
fixed it. Compared all 320 predictions and aggregate metrics before and after correction,
with no changes in decisions or scores.

## Limits and next gate

The oracle boundary is a typed interface inside trusted code, without isolated OS
mounts. External inputs, live provider variability, workflow graph accuracy, evidence
integrity, database behavior and hosted CI have not been validated. No benchmark
on release hardware, deployment, publication or Phase 2 work. Review the development
misses and the provisional policy before authorizing further work. See
[traceability](../traceability.md) for RES-01 through RES-06.
