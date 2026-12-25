# Sensitivity v2 · fresh synthetic validation

The expanded simulator profile met the preregistered point targets on the
primary study. It costs **ten times the planned samples** of kernel-v1.
Small plans retain the original behavior. Real provider effectiveness,
causal explanations and detector superiority remain untested.

## Development decision

The [earlier development study](../status/phase-1-sensitivity.md) isolated
a practical threshold and sampling problem. At 60 slots a five-point shift
averages three failures, short of both the six-failure floor and sufficiently
small Fisher probability. At 300 and three points the clean study succeeded
but only 54/100 noisy changes were confirmed. We doubled that expanded
budget to 600 per probe per window. A three-point decline now needs at least
18 additional failures at equal full coverage. The effect and the two-sided
exact test must both pass, including Holm adjustment and independent matched
confirmation for monitoring. The new implementation computes the same exact
hypergeometric tail by walking adjacent integer weights.

| Development profile | Harmful TP/240 | Noisy TP/100 | Noisy control FP/100 |
|---|---:|---:|---:|
| 60, ten points | 156 | 0 | 0 |
| 300, three points | 240 | 54 | 0 |
| 600, three points | 240 | 97 | 0 |

Selection used only synthetic development seeds 0–519. The 60 and 300
benchmark outputs matched their preserved Phase 3 files byte for byte.
See [development output](development-v2-summary.json).

## Fresh test

[Protocol](protocol-v2.md), [52 frozen inputs](heldout-v2-freeze.json),
[results](heldout-v2-summary.json) and [original held-out report](heldout.md).
The independent unit is a trajectory with its own baseline and four ordered
windows. Both pairs share the baseline. Injection starts in W1 or W3.
The evaluator uses a separate seed range, changed invoice values and wording,
and no labels in the detector signature. The local harness generates
observations and invokes the detector in worker processes. It seals predictions
before joining labels. This is logical separation without an independent
external evaluator. Seeds 14000–17399 are retired. No post-evaluation tuning.

| Primary monitoring, 3,200 units | TP | FP | FN | TN | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|
| Full | 2395 | 0 | 5 | 800 | 1.000 | .9979 |
| Contract-only | 2400 | 0 | 0 | 800 | 1.000 | 1.000 |
| Exact payload | 2400 | 100 | 0 | 700 | .960 | 1.000 |
| Threshold features | 1200 | 200 | 1200 | 600 | .8571 | .500 |
| Corrected features | 1200 | 200 | 1200 | 600 | .8571 | .500 |

Full F1 .99896. Paired, within-cell bootstrap with 10,000 resamples gives
95% intervals for precision [1,1], recall [.99583,.99958] and F1
[.99791,.99979]. Zero unchanged alarms in 100 units (Wilson upper 3.70%)
and 400 windows. No early full alarms. Of 2,400 harmful trajectories, 2,390
confirmed after one window and five after three. Five misses were censored.
Coverage was 2,800/3,200 with 400 abstentions including sparse, incompatible,
timeout and rate-limit strata. Abstentions remain in denominators. No
harmful confirmations on benign or operational controls.

The full method confirmed 795/800 at 5%, 800/800 at 20% and 800/800 at
50%. Two bad-argument, one malformed and two missing-field trials were
missed. Simple contract monitoring had five more clean hits. On the
separate 2% to 7% classifier stress test all four comparators missed all
100 changes. Full monitoring produced TP 93, FP 0, FN 7 and TN 100,
precision 1, recall .93 (95% interval .88–.98), F1 .964. All 200 were
covered. Delays were one window in 88 and three in five. Zero early alarms.
At W1 onset the strict single-window release gate blocked 1197/1200 primary
and 45/50 noisy changes, with zero false blocks in 400 and 50 negatives.

For one declared workflow per probe, primary impact TP 2693, FP 0, FN 7
gives precision 1 and recall .99741 (95% interval .99556–.99926). Flagging
all workflows gave TP 2695, FP 4490, FN 5. Noisy impact was 93/100 with
zero false positives. This measures the specified simple mapping only.

## Reproduction and limits

From backend run the demo, dev and sensitivity commands in the README and
then `python -Im flightrec.benchmark.validation dev`. The one-time command
`python -Im flightrec.benchmark.validation heldout` completed in 546.547 s
using CPython 3.12.12 on an i5-1235U, 12 logical CPUs, 7.69 GiB usable RAM
and four processes, alongside other checks. Results are local under
benchmark/results/heldout-v2 including frozen-source.zip, predictions.json
and rows.json. Reuse those outputs for audit. The evaluator refuses to
overwrite this split. The saved prediction SHA-256 matched the recorded seal.

Primary simulated calls 28,269,000 and known tokens 237,953,241, with
1,007,129 unknown observations. Noisy calls 1,800,000 and known tokens
15,600,000 with no missing usage. No live traffic or spend. Worker retries
are outside the statistical simulator. The benchmark uses complete synthetic
signals. Persisted application evidence omits labels, raw replies and tool
names. Subsequent application work added indexed workload probes and
retention controls. The frozen results apply to the archived kernel.

