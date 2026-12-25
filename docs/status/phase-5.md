# Phase 5 · Evidence and investigation

Local implementation and self-review. [ADR 012](../adrs/012-analysis-and-evidence.md)
and [walkthrough](../api/investigations.md) document the boundaries.

- EVD-01/02. Graph links are scoped to a registered contract and fixed typed
  levels. Frozen incidents separate unmapped contracts and declared workflow
  paths. PostgreSQL exercised confirmation, incident updates and audit.
- EVD-03/04. Parallel exports produced two distinct serial heads. Tests reject
  duplicate, unsafe and unexpected filenames, wrong anchors, byte mutations,
  broken sequences, links and oversized manifests. Integrity without an external
  anchor is self-consistency only.
- EVD-05/06. No raw replies or credentials belong in archives. Reanalysis
  reproduces retained-signal decisions and is marked partial. After withdrawal
  new archives omit the sample evidence and replay becomes unavailable.
- EVD-07/08. The real CLI demo produced pass, warn and block. Gate subprocesses
  checked 0, 5 and 2 respectively. Inconclusive is covered by the API and
  CLI mapping tests. See [validation](phase-8.md).

The original archive demo-2f995fa3.zip under benchmark/results covers synthetic
project f9d3b0b3-7dcc-4fff-bc63-ce41dd6db6ca, baseline
2ea433ca-9eb2-43dc-945f-567b956fc8bd, mixed candidate
6b7353c6-1bff-44c2-9cce-9b8bc0a59f55 and case
f197729e-7b90-4780-807b-a1c140901e15. Its reported head is
3485cc1872dd91a0bbbb553e9b6e0a6eaedf894d487a11822347333477bd53b2.
Capture a head independently to establish trust. The application database
owner is trusted. No digital signature, external witness or legal claim.
