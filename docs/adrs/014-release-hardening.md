# ADR 014 · Sampling, evidence custody and release boundaries

Use an explicit 600-slot simulator suite to select sensitivity-v2. Keep
1–120 repetitions on kernel-v1. Keep 300 internal to the original study.
No automatic budget increases or retries outside the authorized caps.
Bound a suite at 100 probes, 256 contracts and 1,800 slots. An optional
three-digit suffix distinguishes prompts within one synthetic capability.
Reject these extensions and caps above 1,080 on the chat adapter. A single
slot workload measures execution and storage only. It cannot pass statistical
coverage. See [research validation](../research/validation-v2.md).

Support a separate viewer obtaining a checkpoint over an authorized channel.
A trusted checkpoint binds the project, sequence and digest. The CLI refuses
overwrite and wrong scope. A checkpoint bundled with its own evidence cannot
establish independent custody. Require separate controlled storage outside
the application host and authenticated access for the reviewer.

Migration 0005 permits a narrow exception to immutable payloads. After an
admin tombstone, only exact removal of per-observation JSON and the affected
window's replay arrays is permitted. Preserve the run identity, aggregate
counts, decisions and the original chain. A removed report cannot be rebuilt
from the digest. Revoke dependent draft/approved snapshots and reject new
comparisons over expired evidence. An admin can sweep up to ten eligible runs
per transaction. The database owner, WAL and historical backups remain part
of the trust boundary. No claim of forensic disk erasure.

The owner selected Apache-2.0 for project code. No deployment or publication
is authorized. Use private owner reporting and the [operator policy](../operations.md)
until production custodians and infrastructure are verified.
