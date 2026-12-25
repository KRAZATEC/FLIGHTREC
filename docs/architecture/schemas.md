# Canonical logical records v1

Design contract for implementation. Each persisted project record has schema_version
(integer 1), id and project_id (UUID), created_at (UTC RFC3339 with six fractional digits
and Z) and actor_id (UUID, including service principals). Project.id is the scope root.
All references below use same-project UUIDs. Revisions additionally carry immutable
content and digest (lowercase SHA-256 hex). Lists preserve order. Reject duplicate keys,
unknown fields, unsupported versions, nonfinite numbers and invalid Unicode.
Explicit null on optional measurements requires an omission reason. Never impute zero.

| Record | Required content beyond envelope |
|---|---|
| Membership | principal_id, role enum admin/editor/viewer, active flag |
| EndpointRevision | endpoint_id, approved origin, model, adapter version, capabilities, safe parameters, opaque credential reference excluded from exports |
| SuiteRevision | ordered probe revision IDs, display name |
| ProbeRevision | messages with role and content, parameter overrides, positive repeats and token cap, contract revision IDs |
| ContractRevision | validator type/version, locally resolved JSON Schema draft 2020-12 or typed expectation, severity, threshold, missing and truncation rules |
| ExecutionPlan | suite and endpoint revision IDs, resolved controls, sampling and analysis versions, compatibility digest, positive call and token caps |
| Run / Job | plan_id, kind baseline/candidate/confirm/release, idempotency key, state, progress and times / unique run_id, lease owner, generation and expiry |
| Observation | unique run_id + probe_revision_id + zero-based sample index, attempts, status, optional retained response, redaction state, parse state, nullable finish reason, latency_ms and token counts |
| FeatureResult / ContractResult | observation_id, extractor or contract revision, typed value and applicability or verdict, reason code, optional JSON pointer |
| Baseline | pinned runs and eligible observation IDs, control digest, distributions and counts, approval actor/time, state and expiry |
| Comparison | baseline_id, candidate_id, kind, differences, compatibility reasons, sampled IDs, counts per probe, analysis and policy revisions, family, seeds, effects, intervals, tests, decision and reasons |
| GraphRevision | typed nodes and directed edges, aggregation rule |
| Incident | comparison and graph IDs, fingerprint, category, severity, path IDs, state, last seen and transition history |
| Schedule / Budget / AuditEvent | UTC interval and slot, enabled flag / limits, reserves, usage, optional price source and currency / action, resource ID and outcome |
| EvidenceRecord | ADR 006 envelope with record metadata in body |

## State and error semantics

Run queued → running → completed, partial, failed, cancelled or budget_exhausted.
Allow queued cancellation. Completed means every slot executed successfully. Some usable
responses plus failures means partial, none means failed. Explicit cancellation or exhausted
budget takes precedence. Preserve committed samples and report attempted slots, attempts,
successful responses, eligible, excluded by reason, failed executions and failed contracts.

Observation status is ok, transport_error, rate_limited, timeout, provider_error,
cancelled, budget_exhausted or invalid_response (undecodable adapter protocol).
Only ok can enter semantic evaluation. Malformed model JSON is still ok transport.
Contract verdicts are pass, fail, not_applicable or error. Missing required output fails
when observable. Unsupported capability, evaluation error or missing required evidence
cannot pass. Exclude truncation unless explicitly evaluated by the pinned contract.

Baseline draft → approved → superseded or revoked. Expiry invalidates use independently.
Incident suspected → confirmed → acknowledged → resolved, or dismissed with reason.
Reopening appends a linked event. Deduplicate active cases on project, endpoint,
baseline, contract or feature and direction. Freeze endpoint → probe → contract →
component → workflow paths, reject cycles, retain distinct paths, count workflows once.
Any required failure implies potential impact. Show unmapped coverage separately.

API error fields are code, safe message, request_id and bounded safe details. CLI JSON
returns schema_version, decision, reasons, counts and applicable incident/report IDs.
Exit 0 pass or successful non-gate, 2 block, 3 inconclusive, 4 unexpected/configuration
error, 5 warn. Run commands use 0 for success and 4 for execution or configuration failure.
The run CLI has no gate decision. Its wait command requires completed for success.

## Evolution

Keep original bytes and versions. Add explicit reviewed readers or deterministic
upcasters with fixtures before accepting another schema. Version changed semantics,
recompute both sides under shared definitions or abstain. Use Alembic expand/backfill/
contract across compatible deployments, test fresh and prior-version upgrades on real
PostgreSQL and restore a verified backup separately before destructive change. Roll
back application only on compatible schema, otherwise forward-fix or restore.
