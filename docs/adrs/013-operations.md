# ADR 013 · Dashboard and deployment boundaries

The React dashboard uses a single same-origin typed API client and keeps the
bearer in tab memory only. It does not trust UI visibility for authorization.
Use a single installation, a simulator-only worker and a separate optional
scheduler process. UTC slots and per-project transactions handle overlap,
current grant checks, expiry, disable and missed intervals. An execution
reservation checks the schedule deadline again. Project counters omit secrets
and do not emit high-cardinality per-sample labels.

Retain only immutable structural metadata and numeric feature results.
The 30-day visibility cutoff and manual withdrawal suppress individual sample
reads, retained arrays in public reports and replay evidence in new exports.
No raw payload store exists. This does not satisfy physical deletion requests
for immutable metadata. Do not onboard sensitive data.

Release requires independent review of [operator controls](../operations.md),
research limits, licensing and the actual deployment network. Docker templates
do not provision a production host or establish a measured availability target.

## Runtime choice

Build the check and runtime images on digest-pinned Alpine Python 3.12.16.
Windows remains on 3.12.12 for experiment reproducibility. Pin the BusyBox
family and SQLite patch levels. The former Debian image had high and critical
findings. See [scan evidence](../status/runtime-scans.json). The runtime
uses uv at build time only and runs as 10001 with no shell requirement.
Recheck upstream package availability and the scanner database before each
build. Exact pins can disappear from mirrors. Review replacements explicitly.
Production browser writes require the same-origin proxy to validate and strip
Origin. URL query overrides are denied except production sslmode=verify-full.
