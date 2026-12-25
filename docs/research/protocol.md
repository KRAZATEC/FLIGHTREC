# Controlled benchmark protocol v1 · provisional

Hypothesis under test — explicit contracts and declared dependency paths improve
harmful-change classification and potential impact reconstruction on synthetic data.
[Development measurements](../status/phase-1.md) are available. Freeze the protocol and implementation before held-out evaluation.

## Design and separation

One independent unit is a newly seeded trajectory with a fresh baseline and four
ordered candidate windows. Within a unit use one fixed probe each for invoice JSON,
support tool routing and classification. Plan 60 slots per probe per window including
baseline. Windows 1 and 3 are discovery, 2 and 4 fresh confirmation for their respective
discovery. All are disjoint. Baseline reuse makes windows dependent. Do not count
windows, calls or probes as independent units. Separately score release comparisons
at window 1 with nominated endpoint differences only.

Development seeds 0–999, calibration 1000–1999. Reserve 10000–19999 exclusively
for the evaluator. Assign distinct seeds sequentially by row, then listed variant,
then increasing magnitude, then replicate. Use 10 trajectories per cell in development
and calibration, 100 held out. Use 5%, 20%, 50% injection probabilities per eligible
slot for harmful variants. Single cell for each other variant. Independently draw slots
using streams keyed by trajectory, window, probe and sample. Controls use the same
base distribution. Development onset W1, calibration W3, holdout balanced W1/W3
with alternating replicate parity and unseen synthetic invoice values and wording.
Persist injections through W4. Baseline is always pre-change. Label injected regimes
even if no affected slot realizes. Report realized counts separately.

| Stratum and variants | Expected label and impact |
|---|---|
| Unchanged | negative control, empty set |
| Harmless paraphrase | benign wording, empty set |
| Malformed JSON, missing field, valid wrong invoice number | harmful parse, presence or value failure respectively, invoice |
| Wrong tool, invalid argument | harmful selection or argument failure, support |
| Wrong allowed label, explicit refusal replacing required label | harmful expected-label failure, classifier |
| Mixed invoice omission plus wrong tool | harmful, invoice and support |
| Latency doubled | operational only, empty set |
| Timeout, rate limit (60% of slots each in separate variants) | execution only, insufficient coverage |
| Missing usage | unknown token count, semantic control |
| Changed probe revision, sparse candidate of 10 slots | incompatible or insufficient respectively, abstain |

Evaluator owns the assignment, onset, magnitude, affected probes, contract labels
and independently hand-authored workflow sets. Never derive truth from graph traversal.
Separate generator and scorer from analysis. Pass only anonymized, shuffled unit IDs,
ordered windows, legitimate controls and normalized observations to all detectors.
Strip scenario names, seeds, file paths and synthetic markers correlated with labels.
Keep the oracle outside detector mounts. Join only after predictions are sealed.
Freeze code/lock digests, probe and graph revisions, streams, scenario mix, sample
and exclusion rules, comparators, metrics and thresholds before opening holdout.
Retire any exposed holdout. A miss requires development-only revision and fresh seeds.

## Development sensitivity extension

The original dev protocol above remains reproducible. [ADR 009](../adrs/009-weak-changes.md)
adds an opt-in sensitivity experiment on seeds 0–519. Run the original 320 trajectories
at 60 and 300 fixed slots with the same first 60 draws. Keep sparse candidates at ten.
Also compare 100 stationary and 100 changed classifier trajectories with existing
baseline mistakes. These extra 200 are a development stress test and are scored separately.
Use the same synthetic simulator, approval rules, family adjustment, independent pairs
and conservative missing-data handling. Threshold counterfactuals reuse the same signals.
The 300-slot analysis changes only the contract practical margin to .03 from .10.
No default policy changes. Repeated failures form a separate descriptive review signal.
Count windows surviving each stage and trajectories with matched confirmations separately.
See [measured sensitivity](../status/phase-1-sensitivity.md).

## Analysis plan

Apply [ADR 003](../adrs/003-comparison.md). Require approved, unrevoked baseline
≤30 days old, ≥30 eligible observations per side per required probe and ≤20% excluded
slots per side. Count transport failures separately. Exclude unsupported, truncated and
missing semantic evidence as specified in the [schema](../architecture/schemas.md).
Never pool prompts. Examine batch, time, caching and routing dependence. Abstain from
inferential claims when independence fails. Pilot power by simulated effect and variability
on development seeds before freeze. Minimum counts alone do not establish power.

One Holm family per suite and candidate window across all eligible probe × signal tests.
Prelist all contract pass indicators, invoice parse and required-field presence, support
tool and classifier label distributions, character length and latency per probe, and
timeout indicator over attempts' final slot outcomes. Record planned and tested members,
sample IDs, excluded reasons, raw and adjusted p, statistic, effects, direction and version.
Constant identical groups are descriptive with zero effect. Unsupported tests have null p.
Use two-sided Fisher exact for binary outcomes, Wilson 95% intervals per rate and
Newcombe independent 95% difference intervals. Report candidate minus baseline.
Use upper-tail permutation tests on total variation for categories and energy distance
for numeric values, 9,999 label shuffles with PCG64 seed 417 per test, (1 + exceedances
including ties)/10000. Record library versions. Replay requires identical decisions and
counts, absolute tolerance 1e-10 on floating results.

Require Holm adjusted p ≤0.05 AND practical effect. Binary absolute shift ≥10 percentage
points, categorical TV ≥0.15, absolute median length change ≥max(10 characters, 20%
of baseline median), latency increase ≥max(100 ms, 20% of baseline median). Use absolute
floor at zero baseline. Harm requires lower contract pass rate. Match probe, signal and
direction in fresh confirmation (same dominant category gain for categorical changes,
lexical tie break). Discovery alone is suspected. Holm offers no across-time guarantee.

Release priority in order

1. Independently validated explicit critical violation blocks even if other coverage is
   incomplete. Provisional strict profile uses any eligible missing required invoice field.
   Report this deterministic rule separately from statistical results.
2. Invalid baseline, incompatible controls or incomplete required coverage → inconclusive.
3. Harmful statistical regression → block (single eligible window for planned release,
   confirmation required for monitoring).
4. Behavioural-only or operational threshold flag → warn. Otherwise complete → pass.
   CI fails closed on inconclusive and warns with a distinct nonzero code by default.
   Passing does not establish safety or equivalence.

## Comparators and scoring

Use identical recorded slots, eligibility and windows. Compare candidate output against
the set of exact baseline payloads (any unseen value), contract-only (any new failure),
feature-only (practical thresholds without tests), corrected features without contracts,
and full corrected detector. Require a second positive on the same probe for monitoring.
Score generic alerts as harmful predictions for the endpoint-only comparator. Compare
flagging all workflows on alarm with frozen graph traversal against the same oracle.

Report raw TP/FP/FN/TN, precision TP/(TP+FP), recall TP/(TP+FN) and harmonic F1.
Count one harmful prediction per trajectory from first confirmed incident. A pre-onset
alarm is false, a missed post-onset event is a miss. Report both when applicable.
Include harmful abstentions in misses. Report incompatible and sparse controls separately,
benign and operational confusions separately, and coverage as decided/attempted by
stratum. Show false confirmed trajectories / all unchanged trajectories and confirmed
counts per unchanged window. Report delay in windows from onset through first matched
confirmation (confirmation index minus onset), censor misses at W4 and list miss counts.
Micro-average impact over trajectory-workflow pairs, treating absent predictions as empty.
Report calls including retries, known tokens, missing usage, cost estimates separately and
wall time/hardware. No adaptive schedule in v1. Undefined ratios stay unavailable.

Use paired stratified trajectory bootstrap (10,000 resamples, PCG64 seed 418) for
percentile 95% intervals and comparator differences, plus Wilson intervals for unchanged
false-alarm proportions. Provisional held-out point targets are harmful precision and
recall ≥0.85 each, unchanged false-confirmed fraction ≤0.05, impact precision and
recall ≥0.90 each. Undefined or missed targets block associated claims. Report uncertainty,
low power, dependence and synthetic prevalence. No hidden model identity, causal outage,
live superiority or novelty inference.
