# ADR 011 · Execution and reviewed snapshots

Accepted for Phase 3 local use. PostgreSQL owns jobs, attempts, counters and
evidence. A project write lock serializes enqueue and promotion. A short global
advisory transaction lock serializes admission to four leases total and one per
logical endpoint. Workers skip locked jobs and fence writes by run, owner,
generation and server time. Heartbeats at reservation and commit renew a 60 s
lease. No transaction spans provider I/O. Recheck membership, grant, project and
credential generation at each reservation. Cancellation can race an already
reserved call. A late result cannot change a cancelled run.

One run pins its revision tree, capability snapshot, settings, sampling controls,
budget and grant ID. Each slot uses a deterministic run/probe/index UUID and a
database uniqueness constraint. Each attempt reserves one call and the largest
UTF-8 prompt byte count plus its output allowance and 512 framing tokens across
probes. Both caps must cover the first pass. Retries also reserve. Reported usage
replaces the estimate. Missing or lost usage retains the full amount. Reported
usage above the reserved estimate stops further work and
records actual usage. These estimates cannot guarantee a provider bill. Without
prices cost is null. A crash after dispatch can repeat an externally billed call.
A stale worker cannot commit a second sample. Unknown attempts remain visible.

Up to three attempts per slot, including lost reservations. Retry network errors,
timeouts, 408, 429 and 500/502/503/504 with 1 then 2 seconds plus up to 499 ms
jitter. Respect longer integer Retry-After hints up to 30 seconds. Decline retries
on larger or unsupported hints. Authentication failures terminate immediately.
Queued and running are active. Completed means all slots returned ok, partial
means some successful calls amid failure, failed means none. Cancellation and
budget exhaustion have explicit terminal states. A length finish is excluded.
Malformed model content is eligible for contract failure. A malformed protocol
envelope is invalid_response. Analysis decisions are separate.

Persist safe structural features and contract outcomes with the slot. Omit raw
content, arguments, arbitrary labels and tool names. Immutable eligible observation
and feature references preserve the empirical sample. Each probe needs at least
30 eligible samples and 80 percent coverage of a completed baseline run.
Evaluation errors or critical failures prevent drafting. An explicit admin
transition writes actor and UTC time in immutable events, supersedes the previous
endpoint/suite head and moves the pointer atomically. Expiry is evaluated at
approval and compatibility time. Never select an implicit replacement. Same
configuration requires the approved endpoint and fixed test controls. Release
kind nominates an endpoint revision explicitly. List changed settings by name
without exposing binding values. Synthetic perturbations model observed changes.
They remain in the request separately from fixed sampling controls.
