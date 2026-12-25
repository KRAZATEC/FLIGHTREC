# Threat model and retention

Assets include source, lock, local interpreter, CI, PostgreSQL, revision data and tokens. The smoke command
accepts only the documented development settings. It opens no listener, reads no dotenv
file and stores no observations. pytest blocks socket creation. CI isolates checks in
a networkless container after dependency acquisition. Review registry hashes, licenses,
build context, actions and image provenance on updates. Do not pass secrets to builds.
A malicious dependency at install time remains a risk. Scan and pin image digests before
release. These checks do not certify a production system.

## Current control plane

The [access decision](../adrs/010-control-plane.md) describes token scopes and
operator trust. Membership and project predicates protect every business resource.
The database enforces composite ownership constraints and rejects revision updates
and deletes. The database owner remains trusted. Keep development ports on loopback.
The ASGI input boundary limits JSON size before decoding, checks keys, rejects
recognized secret patterns and emits safe errors. Pattern checks cannot certify
arbitrary text as secret-free. Use synthetic data only. Installed profiles have no live provider binding. Operator tokens are displayed once, scoped grants are returned once.
Rotate compromised credentials and explicitly revoke any independent child grants.
Tests include a synthetic sentinel search across response, captured logs and database
rows. Infrastructure logs and backups are outside that test. Use no-access-log local
startup instructions. Integration tests opt into a separate database over loopback.

## Current research boundary

Use only synthetic fixtures. The benchmark reads fixed local paths, has no endpoint
or plugin setting and never executes tool requests. It writes JSON to stdout. Keep
redirected results local. Contract caches hold a bounded number of synthetic inputs
in process memory. The research runner has no durable observation store. The evaluator
can read the development oracle, while the detector takes only typed windows.
This is a logical boundary inside one trusted process. Isolate the evaluator and
review the split before any held-out study. Schema checking uses only a restricted
local subset with byte, depth and collection caps. See ADR 008.

## Design controls and required negative tests

Follow the [data flow](../architecture/overview.md). Future boundaries must pass these
checks before exposure.

| Boundary and threat | Control and test |
|---|---|
| Browser/CLI → API, forged scope or session | ADR 005, cross-project reads/writes/exports, expired token, viewer mutation, CSRF rejection, narrow CORS, secure headers and escaped malicious output |
| Suite → parser, resource abuse | Safe YAML and strict JSON, local schemas only, cap bytes, depth, aliases, regex complexity, tokens and tool counts. Reject remote references, executable tags and oversized input |
| Queue → adapter, duplicate charges | Reject absent caps, reserve calls and worst-case tokens atomically by project and endpoint, bound queues and rates, reconcile known usage only. Test crash, cancellation, out-of-budget concurrent retries and unknown usage |
| Adapter → network, credential theft | ADR 004, test disallowed host, redirect, DNS changes, IPv4/IPv6 reserved ranges, metadata and secret sentinel in logs, errors, DB, UI and bundles |
| Model → storage/rendering, injection | Treat text and tool proposals as data. Never execute tools. Allowlist metadata, strip headers, redact before persistence, escape reports and UI. Test hostile markup and truncated payloads |
| DB → archive, forgery or leakage | ADR 006, test concurrent append, one-byte mutation, missing or extra members, traversal, symlinks, decompression limits and mismatched trusted head |
| Operator → restore, expired data | Isolate backups and keys, test restoration to separate DB, reapply deletion records before access and compare independent head |

## Execution boundary

The worker rechecks the originating grant and uses short fenced reservations.
An interrupted attempt may already have been billed. Stale writes are rejected.
An operator-supplied chat binding is a trusted dependency. No API request sets a
URL or transport. Exact HTTPS origin and path checks precede credential access.
All resolver answers must be public unicast. Numeric dialing retains hostname
TLS verification, with no proxy or redirects. Connect/read/transport budgets
are 3/8/15 seconds and bodies are capped at 65536 bytes. DNS and secret lookup
are separate injected operations. Bound them independently before live trials.
Network-layer egress controls remain necessary against routing changes. The
simulator has no network transport. The CLI sends bearers to loopback only.
Verify local service ownership to avoid disclosing tokens to unrelated listeners.

## Privacy lifecycle

Synthetic only. Require explicit review before any other data. Keep raw retention off.
Process in memory, retain only permitted redacted content with omission reasons.
Restrict payload viewing/export to separately privileged principals. Proposed project
TTLs are 30 days for synthetic redacted content and 90 days for derived data/metadata,
pending owner and legal review. Keep erasable content outside immutable ledger bodies,
including identifiers that could disclose content. Audit expiry with minimal tombstones,
invalidate caches and derived copies, disclose unavailable or partial replay. Determine
backup expiry before collection. Operator-held exports require separate deletion.
Revoking application access cannot recall downloaded copies. Log request IDs, state
and timing only. Exclude credentials, raw payloads and high-cardinality metric labels.
