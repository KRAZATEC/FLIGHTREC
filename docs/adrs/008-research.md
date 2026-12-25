# 008 · In-memory research kernel

Accepted for Phase 1. Freeze effects and sample sizes during the development run.
Limit seeded simulation to the development partition and a fixed, synthetic response
vocabulary. No HTTP transport, tool execution, persistence or privileged actions.
A more realistic stochastic model will require independent calibration and fresh
evaluation data. Do not generalize from constant passing baseline contracts.

## Input and model

Use the [suite](../../examples/suites/dev.yaml) as the executable schema example.
Accept UTF-8 JSON or restricted safe YAML, version 1, 1–120 repetitions and one
to three unique probes named invoice, support or classifier. Each uses a plain prompt,
64–512 output token cap and 1–16 contracts. These names select fixed capabilities.
The simulator treats a changed prompt as a revision change. It does not interpret
natural language. It reports a character-based token proxy when available.
The research format specializes the illustrative blueprint syntax to these fixtures.

Reject duplicate keys, aliases, explicit YAML tags, unrecognized fields, excessive
nesting, nonfinite numbers and files over 65,536 bytes. Strictly parse JSON before
contract checks. Accept a bounded subset of Draft 2020-12 with local properties,
required, boolean additionalProperties, primitive enums, type, date, numeric bounds,
length and items. Reject references, pattern matching and unknown keywords. Field
contracts address top-level keys. Tool calls are recorded strings only. Classifier
labels use exact comparisons. Missing usage and absent refusal signals remain unknown.
A non-ok, incomplete or truncated observation is ineligible for semantic evaluation.
A successfully transported malformed payload fails parsing. Only observed omission
of a required field triggers the strict invoice rule. This rule is separate from
statistical confirmation and may block with inadequate coverage elsewhere.

Use frozen Pydantic records and tuples. Strict JSON parsing precedes suite construction.
Pin a plan to its full suite, endpoint and analysis. Assign deterministic UUIDs to
synthetic runs and fixed UTC instants one hour apart. Slot identity is run, probe and
index. Digests of the pinned model encoding support local replay comparisons. They
are development fingerprints only. ADR 006 governs future evidence serialization.

## Computation and separation

Keep generation in simulator and scoring in benchmark. Only typed plans and normalized
observations cross into statistics. The detector imports neither the scenario catalogue
nor the scorer. An evaluator-owned development file supplies variant order, labels and
expected workflow sets. Deterministically shuffle unit order with PCG64 seed 419.
The evaluator constructs predictions before joining labels. This process-level design
assumes trusted research code. Require physical separation for later held-out evaluation.

Choose integer hypergeometric weights for exact two-sided Fisher tests. Discrete
permutations shuffle group labels on pooled ranks. Prefix counts at support boundaries
give total variation or the integral of squared CDF differences for energy distance.
Reuse fixed PCG64 draws for equal sample sizes, with bounded caches. Report one Holm
family per suite/window, descriptive constants and null tests for insufficient signals.
Adjust the feature-only comparator over its own eligible feature family. Contract
pass declines alone drive full statistical harm signals. Require the same declining
contract in a discovery/confirmation pair. Generic comparators match on probe.
See the [protocol](../research/protocol.md) for thresholds and limitations.

All trajectories start at W1. Negative controls with no alarm include abstentions
in the binary classification table. Inspect separate coverage before interpreting TN.
Release uses W1 alone with strict policy. Conditional percentile intervals use 10,000
paired within-cell multinomial bootstrap replicates. A degenerate interval on uniform
fixtures does not imply certainty. Use Wilson bounds for unchanged controls.

## Dependency review

Pin transitive versions and wheel hashes via uv.lock. Use Pydantic for strict records,
PyYAML with a restricted SafeLoader, jsonschema for local validation and NumPy for
seeded vectorized sampling. Hypothesis and type stubs are development-only. Avoid
adding an external model SDK or DB client. Recheck the numerical fixtures, stored
digests and bootstrap output before changing library versions. Security scanning and
license clearance remain separate release checks.
