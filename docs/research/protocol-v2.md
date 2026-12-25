# Prospective sensitivity-v2 experiment

Apply [v1](protocol.md) with the following explicit changes. Synthetic data
only. Use 600 repetitions per probe and a 3 percentage point contract floor.
Preserve the two-sided Fisher test, Holm family, alpha, noncontract effects,
fresh confirmation and strict release rule. Budget is ten times v1.
Do not infer equal-budget improvement.

Development uses seeds 0–519 with the same primary, stationary 2% and
2% to 7% classifier strata as the previous sensitivity study. Holdout uses
14000–17199 for the 32 primary cells and 17200–17399 for the separate noisy
stress study. W1 then W3 onset alternating within cells. Controls stay at 2%.
Invoice values EVAL-8231 and EVAL-8232, wording Sent and Settlement acknowledged.
Shuffle PCG64 seed 421. One matched workflow per probe, same four windows and
all five comparators on identical draws. Score primary and stress separately.
Count early positives separately and report any such full alarms as a failure
of temporal specificity. Keep original point gates. Freeze hashes before
generation and seal predictions before scoring. No tuning after opening.
The local simulation harness owns assignments, with only normalized windows
entering detection. This is a logical separation, without a blinded third party.
