# 009 · Development sensitivity experiment

Decision recorded before running the alternative profile. Scope is synthetic Phase 1
development only. Retain the 60-slot primary experiment, 10-point threshold, strict
release rule and byte-replay checks. No change to loaded suite limits, paid sampling,
production policy, calibration or held-out evaluation. No adaptive selection.

## Mechanism and planning

With zero failures in 60 baseline slots, three failures in the next 60 give a two-sided
Fisher p of 0.244. Six are required to meet the practical threshold. Six yield raw
p 0.0274, insufficient as the smallest of two or more tests under Holm. Measure losses
at observed decline, effect floor, raw significance, adjusted significance and fresh
same-contract confirmation. Name each denominator. The expected weak change (5 points)
is smaller than the original minimum worthwhile change. A miss at that magnitude is
consistent with the original policy.

For a distinct sensitivity objective, choose a 3 percentage point minimum contract
decline. This provisional margin lies below the 5-point target and must be reviewed
for real requirements. Retain all noncontract thresholds. Keep two-sided Fisher,
Holm at 0.05 and both disjoint discovery/confirmation pairs, with the same approved
baseline. Plan for at least 90% trajectory detection under a clean baseline, independent
Bernoulli failures at 5%, and the conservative first Holm cutoff 0.05/22 (all 22
planned tests). For each multiple of 60 through 300 find the smallest passing failure
count k. Compute q = Pr[Binomial(n, .05) ≥ k] and 1 − (1 − q²)² for two pairs.
At 240 slots this gives 82.7%, at 300 it gives 98.4%. Choose 300, the first passing
grid size. This bound relies on an always-clean baseline. It does not apply to
stochastic baseline errors. Increased sampling is costly and remains opt-in.

## Comparisons and controls

Replay the same 320 development seeds at both sizes, preserving the first 60 draws
per probe (sparse candidates stay at ten). Evaluate both practical floors at each
size on identical Fisher and adjusted probabilities. Separately record repeated
violations for investigation on the original budget. Require zero baseline failures
and at least two observed failures of the same contract in both eligible windows of
a pair. This is a descriptive review signal only. Never count it as confirmed drift,
combine its positives with the statistical detector, or use it to block releases.

Use additional development seeds 320–419 with unchanged 2% classifier errors,
420–519 with a 2% baseline rising to 7%. Use the same label simulator for baseline and
candidate. The classifier has no critical rule. Treat these synthetic baselines as
approved. Report false alarms separately, including the advisory and contract-only
comparators. Keep blank, sparse and incompatible cases in coverage accounting.
No label, injection rate or seed crosses the detector interface. Score only after
prediction. Compare matched trajectories across profiles. Do not pick a winner by
maximizing a development score. Keep future studies and external claims gated.
