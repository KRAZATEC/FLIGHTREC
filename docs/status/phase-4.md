# Phase 4 · Comparison and policy

Local engineering tests passed. The research sensitivity limits remain blocking.
See [ADR 012](../adrs/012-analysis-and-evidence.md) and [API](../api/investigations.md).

- DET-01 and DET-03. Stored signals use pinned feature and analysis versions.
  Fisher, Wilson, Newcombe, permutation and Holm routines are reused. Reports
  distinguish per-probe missingness from unretained label and tool distributions.
- DET-02 and DET-05. Strict critical failure, missing coverage, statistical harm,
  warning and complete outcomes have separate reason codes. The gate rechecks
  baseline validity. No pass is interpreted as equivalence.
- DET-04. New confirmation windows require the preceding discovery, fixed policy,
  matching controls, later timestamps and matching harmful signal. Repeated
  monitoring uses at most four looks. Logs include look and version.
- DET-06. Earlier tests and the persisted flow passed on disposable PostgreSQL.

The integration.py test_gate_flow captured example comparison IDs
e55434dd-c32e-4f91-a97c-a42991b30471 (pass),
32ef8352-d52d-4c6d-a0ca-92355506de25 (length warning),
83c66294-3f01-40fc-adca-10430f53f9b5 (critical block) and
d77da371-1f18-4f7b-8bea-f97ffbf843c8 (confirmed harmful value).
The cancelled run yielded inconclusive. These test IDs belonged to temporary
databases. See [final checks](phase-8.md) for command outcomes and evidence.
