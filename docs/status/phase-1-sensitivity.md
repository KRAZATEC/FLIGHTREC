# Phase 1 · Weak-change investigation

Development-only follow-up, 2026-12-24. Phase 2 remains unstarted. The original
monitoring and release profiles are unchanged. See [ADR 009](../adrs/009-weak-changes.md)
for the sampling calculation and [summary JSON](../research/sensitivity-summary.json)
for scores, denominators, confidence intervals, delay, per-cell results and settings.

## Why weak changes were missed

The 5% regime produces three failures on average per 60 slots. Six were needed for
the original 10 percentage point practical threshold. Even if three failures counted
as practically important, a two-sided Fisher test comparing 0/60 with 3/60 gives
p = .2437. Holm correction and fresh confirmation reduce the available evidence further.

| On the 80 weak trajectories | 60 slots, 10 points | 60 slots, 3 points | 300 slots, 10 points | 300 slots, 3 points |
|---|---:|---:|---:|---:|
| Windows with any contract decline / 320 | 299 | 299 | 320 | 320 |
| Also meeting practical threshold | 34 | 259 | 0 | 310 |
| Also passing raw Fisher p ≤ .05 | 34 | 34 | 0 | 310 |
| Also passing Holm p ≤ .05 | 3 | 3 | 0 | 310 |
| Trajectories confirmed / 80 | 0 | 0 | 0 | 80 |

The first four rows count windows with at least one qualifying contract. The last
counts independent trajectories with a matched decline of the same contract in
W1/W2 or W3/W4. The 60-slot run had three qualifying windows and no matching pair.
Larger samples alone made the measured shifts more concentrated below the original
10-point floor. The improvement depends on a different practical objective **and**
more observations. It cannot be attributed to a better equal-budget test.

Case 50 shows the distinction between a violation and drift. The four invoice
omission counts were 2, 3, 1, 1 at 60 slots and 15, 20, 12, 6 at 300. The original
release blocked on the first observed critical omission. Only the expanded experiment
confirmed statistical drift at W2. A separate descriptive review signal can identify
recurrence at 60 slots. It cannot block a release or confer statistical confirmation.

## Paired evidence

The first 320 primary development trajectories are identical in assignment and seed
across profiles. Each expanded window includes the original draws. Sparse windows
remain at ten. No test uses credentials or any real endpoint. Seeds 320–419
are stationary classifier controls with 2% error probability. Seeds 420–519 move
from 2% to 7% from W1. The control and change arms have distinct seeds. These are
additional development fixtures. No calibration or held-out data were accessed.

| Confirmed detector | Original 60 | Expanded 300 |
|---|---:|---:|
| Weak, moderate, strong hits out of 80 each | 0, 76, 80 | 80, 80, 80 |
| Primary TP / FP / FN / TN | 156 / 0 / 84 / 80 | 240 / 0 / 0 / 80 |
| Precision / recall / F1 | 1 / .65 / .788 | 1 / 1 / 1 |
| Decided trajectories | 280/320 | 280/320 |
| Confirmed after 1 / 3 windows, censored | 143 / 13 / 84 | 236 / 4 / 0 |
| Primary simulated calls | 282,000 | 1,405,200 |
| Known token proxy / unknown slots | 2,304,499 / 15,862 | 11,481,489 / 79,088 |
| Noisy TP / FP / FN / TN | 0 / 0 / 100 / 100 | 54 / 0 / 46 / 100 |
| Noisy precision / recall / F1 | undefined / 0 / 0 | 1 / .54 / .701 |
| Noisy simulated calls | 180,000 | 900,000 |

The primary binary confusion table counts abstentions as no alarm. Each profile
abstains on the same 40 timeout, rate-limit, changed-revision and sparse trajectories.
These are not passes. The separate first-window release decisions were 172 blocks,
40 inconclusive, 88 passes and 20 warnings originally. At the larger budget they were
239 blocks, 40 inconclusive, 21 passes and 20 warnings.

On noisy changed data, 400/400 expanded windows had a decline, 341 met the new
floor, 307 passed raw significance and 214 survived Holm. Just 54 trajectories
confirmed, 38 at W2 and 16 at W4. Detected cases averaged 4.65 baseline errors out of 300 versus 8.63 in misses. This is a descriptive association. The 95% within-cell bootstrap recall interval
was 44–64%. Baseline reuse makes the four windows dependent. The clean-baseline
power calculation cannot be applied to a noisy baseline. No confirmed false alarms
occurred in 100 stationary noisy controls (Wilson 95% interval 0–3.70%) or ten
unchanged clean controls (0–27.75%). Perfect clean results have degenerate bootstrap
intervals and do not establish generalization.

At 60 slots the descriptive review signal captured 70/80 weak cases but raised 5/100
alerts on stationary noisy controls. Contract-only captured 79/80 weak cases, yet
raised 16/100 noisy false alerts. Both captured 27/100 noisy changes. At 300 slots
both captured 0/100 noisy changes. Their requirement of a previously unobserved
failure is poorly suited to an already imperfect baseline. Contract-only still
matched the expanded statistical detector on the clean primary split.

**Recommendation.** Keep both budgets explicit. Use the expanded profile for
development sensitivity work when a 3-point change is worth investigating. Agree
on a minimum meaningful change and cost ceiling before considering production
use. Further work should plan power for nonzero baseline failures and validate
other error distributions. Neither the held-out gate nor a superiority claim has
been established.

## Actual validation

Local uncommitted Phase 1 working tree. Added statistics/monitoring.py, benchmark/study.py
and test_sensitivity.py. Updated immutable plan types, synthetic generation, contract
threshold handling, benchmark entry point and paired metrics. Reused feature extraction
for identical payloads within a single probe/window while retaining every slot.
No dependency changes. See [setup and commands](../../README.md).

Windows x64, CPython 3.12.12, uv 0.9.2. Commands from backend use the local cache
and Python installation directories in README. Docker commands from root used a
clean copy of the same 28 build inputs under .uv-cache/phase1 to avoid Windows
cache permissions. Timings include concurrent checks and are not performance claims.

| Command | Exit | Actual result |
|---|---:|---|
| .venv/Scripts/python check.py before changes | 0 | Original 64 passed |
| uv lock --check --offline and uv sync --locked --offline | 0 each | 31 packages |
| .venv/Scripts/python check.py | 0 | Smoke, Ruff lint/format and strict mypy passed, 75 tests in 6.89s |
| .venv/Scripts/python -Im pytest tests/unit -q | 0 | 75 passed in 5.36s |
| uv build --offline --no-build-isolation | 0 | Source distribution and wheel built |
| .venv/Scripts/python -Im flightrec.benchmark dev | 0 | Before 53.45s, final 25.42s, byte-identical to Phase 1 |
| .venv/Scripts/python -Im flightrec.benchmark demo | 0 | All nine original outcomes |
| .venv/Scripts/python -Im flightrec.benchmark demo --json | 0 | Original byte match |
| .venv/Scripts/python -Im flightrec.benchmark case 50 | 0 | Original byte match |
| .venv/Scripts/python -Im flightrec.benchmark sensitivity | 0 | 148.23s initial, 192.58s final including added metadata and release digests |
| .venv/Scripts/python -Im flightrec.benchmark sensitivity INDEX | 0 each | 50, 320, 420 matched both profiles, all 30 digests |
| docker build -f .uv-cache/phase1/infra/Dockerfile.check -t flightrec-check .uv-cache/phase1 | 0 | Linux image built |
| docker run --rm --network none flightrec-check | 0 | Smoke, lint, format, mypy on 19 files, 75 passed in 7.51s |
| docker run --rm --network none flightrec-check .venv/bin/python -Im flightrec.benchmark demo | 0 | All nine outcomes |

The first round-trip check rejected serialized 300-slot plans. Added explicit internal
plan decoding and round-trip coverage for both budgets. The public suite loader retains
the 120-slot limit. Initial lint findings for unused variables and imports were fixed.
No remaining local check failure. Hosted CI was not run. The full benchmark ran locally
on Windows, while the container ran the suite and demo without networking.

Local outputs under benchmark/results include before.json, final-dev.json, paired.json
and replay-50.json, replay-320.json and replay-420.json. Compare the original budget
against dev.json and the repeat against sensitivity.json. Verification matched all
1,600 original monitoring/release digests, all 1,040 repeated profile predictions,
all common row fields and all aggregate scores. The final paired file adds baseline
counts, release digests and settings to the initial run. The tracked summary omits
individual rows and adds changed-noise stage totals from seeds 420–519.

- Original dev SHA-256 925da13ecd96f044f08afc27bbbfc7c9f35d51ef8a65512c8aed523ff3352390
- Final paired SHA-256 d2083d9d1ed6c1548408826bccca7d3c1d8de063c31823e8676b4513a1e64156

No Phase 2 implementation, provider calls, deployment, publication or external spend.
