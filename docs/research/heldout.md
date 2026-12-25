# Held-out evaluation v1 · release claims blocked

This is a synthetic research-kernel experiment. It tests the original fixed
60-slot profile with all features in memory. Persisted reports omit arbitrary
labels and tool names. These are not live provider performance estimates.
No model identity, relative superiority, outage or novelty claim is warranted.

## Frozen inputs and limitations

The evaluator wrote [source hashes](heldout-freeze.json) before generating
the first trajectory. [Protocol](protocol.md) and [results](heldout-summary.json)
cover 32 scenario/magnitude cells × 100 independent trajectories. Seeds
10000–13199 are retired. Each unit has a new baseline, four ordered candidates,
paired discovery and confirmation, alternating change onset W1/W3 and changed
invoice values and wording. The kernel received normalized windows without
scenario labels. All ablations used identical inputs. Predictions were written
before the scoring join. The evaluator and detector shared a Python process.
The oracle was logically separated, without independent filesystem isolation.
No independent external evaluator or owner sign-off. Do not reuse this split
to choose a new threshold. Later application fixes have no new holdout score.

Reproduce the original run only for audit from the frozen kernel and lock.
From backend use `python -Im flightrec.benchmark.holdout` in a fresh checkout
with an existing empty benchmark/results directory. It creates heldout-v1 once,
refuses to overwrite it and writes freeze.json, predictions.json, rows.json
and summary.json. Local generated files are ignored by Git. All development
and sensitivity studies remain separate. New revisions require development-only
selection and an independently frozen, unused evaluation bank.

## Monitoring outcomes

| Method | TP | FP | FN | TN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Full corrected contracts | 1532 | 0 | 868 | 800 | 1.000 | .638 | .779 |
| Contract-only | 2361 | 0 | 39 | 800 | 1.000 | .984 | .992 |
| Exact output | 2361 | 100 | 39 | 700 | .959 | .984 | .971 |
| Practical thresholds only | 1149 | 200 | 1251 | 600 | .852 | .479 | .613 |
| Corrected features only | 1128 | 200 | 1272 | 600 | .849 | .470 | .605 |

For the full detector, paired within-cell trajectory bootstrap 95% intervals
from 10,000 resamples were 1.000–1.000 precision, .632–.645 recall and
.774–.784 F1. Control false-confirmed units were 0/100, Wilson 95% interval
0–.037. Zero confirmations across 400 unchanged windows. No early full alarms.
Of confirmed harmful units 1,493 took one window from onset and 39 took three.
The other 868 were censored at W4. Coverage was 2,800/3,200. Timeouts, rate limits,
changed controls and sparse candidates accounted for 400 abstaining trajectories.
Unchanged, paraphrase, latency-only and missing-usage scenarios produced no
confirmed harmful alarms for the full detector. See the JSON for each stratum,
W1 gate outcomes and comparator uncertainty.

Only **1 of 800** harmful trajectories at 5% injection was confirmed, compared
with 731/800 at 20% and 800/800 at 50%. A ten-point practical floor, corrected
testing and repeat confirmation have low sensitivity to a five-point shift.
The simple contract-only comparator had higher recall in this clean synthetic
setting. This does not resolve the noisy-control limitations of the earlier
[development investigation](../status/phase-1-sensitivity.md).

In W1-onset units the separate release gate blocked 875/1,200 harmful cases,
with 0 false blocks and 400 true negatives. Recall .729, 95% interval .720–.738.
The endpoint-to-workflow mapping used one declared workflow per probe. Its
micro counts were TP 1,705, FP 0 and FN 995, precision 1.000 and recall .631.
Flagging all workflows yielded TP 1,727, FP 2,869 and FN 973, precision .376
and recall .640. This simple mapping does not measure general graph accuracy.

## Cost and decision

2,835,000 simulated samples, 23,865,383 known synthetic tokens and 100,734
missing usage observations. Wall time 668.94 seconds on an Intel Core i5-1235U,
10 cores, 12 logical CPUs and about 7.69 GiB usable RAM, alongside other checks.
No external requests or price estimate for this experiment. Unchanged false
alarms and precision met the provisional targets. Harmful recall missed .85
and impact recall missed .90. **No-go for the associated reliability claims.**
