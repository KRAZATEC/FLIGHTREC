# FLIGHTREC — Phase-wise Codex Implementation

**Build guide for Codex | v1.0 planning baseline | 2026-12-24**

Companion specification: `FLIGHTREC - Production Blueprint.md`. The blueprint defines product scope, architecture, statistical semantics, security and release criteria; this guide defines execution order and verification. Both are planning documents, not evidence that a repository exists or tests have been run.

## 1. How to hand this project to Codex

1. Create or select an empty/private repository for FLIGHTREC; put both Markdown files in `docs/spec/` (keep exact filenames). Open that repository in Codex.
2. Start with Phase 0 and paste the master prompt below. Give one phase at a time; review the diff and phase report before authorizing the next phase. Preserve the previous phase's working state.
3. Supply any existing repository and local constraints, target OS/container runtime, external provider choice (optional), budget and repository/license preference. **Never paste provider keys in prompts or commit them.** Simulator-only should work without keys or paid resources.
4. Have Codex create `AGENTS.md`, `docs/adrs/`, `docs/implementation-status.md`, test targets and a traceability matrix from this document. Keep status and ADRs updated after each phase.
5. Use feature branches/commits with focused changes when available. Do not ask Codex to deploy, publish, change infrastructure, spend API credits or push commits without your explicit approval. Local inspection/build/test is the default.

### Paste this master prompt at the start of the Codex project

```text
You are building FLIGHTREC, an AI endpoint forensic and release-intelligence
platform. Read docs/spec/FLIGHTREC - Production Blueprint.md and
docs/spec/FLIGHTREC - Phase-wise Codex Implementation.md completely.
Treat the blueprint as the product/domain specification and the phase guide
as the execution sequence. Inspect the repository and applicable AGENTS.md.
Preserve existing files and user changes. Start at the earliest unfinished
phase; do not start a later phase before the current acceptance gates pass
or I explicitly approve a constrained exception.

Work offline-first with synthetic data and a deterministic simulator. Do not
call paid/external APIs, publish, push, provision infrastructure or deploy
without approval. Keep secrets out of source, prompts, logs and evidence.
Use a modular Python/FastAPI/PostgreSQL monolith with separate worker and
scheduler entry points; use React/TypeScript only after the research slice.
Use supported toolchain versions, record them, pin dependencies and define
documented repeatable commands. No fake results, mock success, hidden TODOs,
or unsupported provider identity claims. Do not create fake test reports.

For this phase:
1. Inspect repo and summarize existing state, assumptions, scope and plan.
2. Create or update ADRs, implementation status, requirement mappings and
   tests for the phase. Clarify blockers if they could change scope/security.
3. Implement a small complete vertical increment with clean interfaces,
   migrations where necessary, meaningful tests and documentation.
4. Run actual available lint/type/test/build/integration commands; report
   exact commands, exit status, failures and what was not run. Fix failures
   or explain the blocker instead of marking the gate passed.
5. Stop after the requested phase. Return a phase completion report:
   changed files, architecture decisions, acceptance evidence, risks,
   manual validation steps, and prerequisites for the next phase.

Ask before destructive edits, external spend, or deployment. If a spec is
ambiguous, choose the smallest safe reversible default and document it.
If contradictory requirements affect integrity or security, stop and ask.
```

### Per-phase command prompt template

```text
Implement Phase N only from the FLIGHTREC phase guide. Confirm all preceding
phase gates and current repo state first. Use the phase deliverables and
acceptance tests as requirements. Run the documented checks, update the
traceability and status docs, report actual evidence and stop for my review.
Do not implement deferred features or silently weaken acceptance criteria.
```

## 2. Global engineering contract

### Stable conventions Codex must establish

- Python package under `backend/flightrec/`; pure functions for features, contracts, comparisons, graph and hash canonicalization; typed domain objects, immutable revisions and explicit states.
- Common schema version and clear migration policy. Generated OpenAPI client or a single typed frontend API layer. Server is authoritative for authorization and decisions.
- No external network in default tests. Run provider smoke only with explicit opt-in and a configured budget. Avoid storing protected/sensitive data in sample fixtures.
- Every new API/resource has project ownership, auth checks, request validation and safe error handling before any production exposure. No dynamic scripts, remote schema references, auto-executed tool calls or arbitrary endpoint egress.
- Use proper code review and offline deterministic test fixtures. Integration tests use real PostgreSQL; SQLite does not substitute for PostgreSQL locking/concurrency verification.
- UTC storage, canonical serialization, no NaN/Infinity, deterministic algorithm seeds, pinned versions and known tolerances for replay. Distinguish observed metadata from assumptions.
- Maintain usable README, threat model, architecture docs, research protocol and changelog. Keep fixtures explicitly synthetic. No hidden placeholder screens, fake dashboard data presented as measurements, or test stubs as final feature.

### Build/test command contract

Phase 0 establishes the exact executable commands for the selected environment. These are intended interfaces, not claims that these targets already exist. Prefer cross-platform Python scripts plus direct CLI equivalents; avoid making GNU Make mandatory on Windows. Use `python -m` commands where possible and document environment activation or container variants.

| Proposed check | Example command after setup |
|---|---|
| Bootstrap | `docker compose up -d postgres` and documented Python/Node install from locks |
| Migrations | `python -m alembic upgrade head` from backend with test DB configuration |
| Backend lint | `python -m ruff check backend` |
| Backend format check | `python -m ruff format --check backend` |
| Backend types | `python -m mypy backend/flightrec` (or chosen strict type checker) |
| Unit tests | `python -m pytest backend/tests/unit -q` |
| Integration tests | `python -m pytest backend/tests/integration -q` using disposable Postgres |
| Security tests | `python -m pytest backend/tests/security -q` |
| Benchmark | `python -m flightrec.cli benchmark --config benchmark/protocol/dev.yaml` (entry point and exact syntax to establish) |
| Frontend validation | `npm ci`, `npm run lint`, `npm run typecheck`, `npm run test`, `npm run build` from frontend |
| Full UI E2E | `npm run test:e2e` with isolated demo backend and test DB |
| Local smoke | `docker compose --profile demo up --build -d` then documented smoke script |
| Offline verifier | `flightrec verify <bundle.zip> --json` |

Use supported package managers and dependency lockfiles; do not invent commands or pass reports before implementing them. Record how to run each on PowerShell and in CI/container. No test uses production DB/endpoint. If runtime restrictions prevent commands, report `NOT RUN` with reason and reproducible instructions; never silently skip a gate.

### Definition of done for every phase

- Required behavior implemented, states/types/errors documented; relevant tests actually pass or report blocked.
- No unrelated edits, secrets, unreviewed hard-coded paths, generated dependency folders or accidental artifacts committed.
- New DB schema changes migration-tested; all previously completed phase tests remain green.
- `docs/implementation-status.md` captures phase status, exact commands and evidence paths, open blockers, ADRs, and remaining work.
- `docs/traceability.md` maps requirement ID to source, test(s), status and phase. No invented check results.
- Manual demo / verification instructions are repeatable from clean state.

## 3. Phase map and dependency order

| Phase | Objective | Primary release artifact | Depends on |
|---|---|---|---|
| 0 | Repository/spec/ADR/research protocol | Development baseline | Owner choices or safe defaults |
| 1 | Offline research kernel and simulator | Reproducible controlled experiment | 0 |
| 2 | Persistence, auth and revisioned control plane | Durable API | 1 |
| 3 | Safe provider execution, budget/queue and baseline | Durable run pipeline | 2 |
| 4 | Contracts, statistical detection and release policies | Repeatable decisions from persisted data | 3 |
| 5 | Impact, incident evidence, exports and CLI | End-to-end forensic case | 4 |
| 6 | Dashboard and complete demo UX | Developer preview | 5 |
| 7 | Scheduler, CI, deployment hardening | Self-hosted release candidate | 6 |
| 8 | Validation, security, benchmark and release | Production-ready v1 gate | 7 |

Suggested 8–12+ working weeks for solo development with review, depending on validation. Sequence and acceptance gates are authoritative, not dates. Phase 1 validates the research premise before committing to full infrastructure. Reuse its code rather than reimplementing algorithms later.

---

## PHASE 0 — Foundation, decisions and research protocol

**Goal:** establish an executable repository and eliminate ambiguous foundations before writing application features. Estimated 2–4 working days.

### Codex tasks

1. Inspect repo status, existing structure, installed runtimes, Docker availability and applicable repository instructions. Do not overwrite user changes. Create a scaffold only if absent.
2. Establish repository structure from blueprint; define backend project config, locked dependencies, minimal frontend placeholder only if needed, lint/format/type/test configs, ignore patterns, `.env.example` (no real secrets), docs folders and CI test skeleton. Select supported versions by verifying actual tooling; document direct and Docker setup.
3. Create `AGENTS.md`: code structure, phase gates, minimum validation, external-call prohibition, security and testing rules; keep short and stable.
4. ADRs: modular monolith + worker + database queue; simulator/test-first; comparison semantics; credential/egress model; project authorization; evidence hash profile; initial deployment and license pending owner decision.
5. Define canonical schemas, run/observation statuses, policy outcome/CLI codes, requirement IDs, global test strategy, benchmark protocol and scenario oracle boundary; record planned significance families, practical effects, independent evaluation units, development vs held-out seeds, comparators, provisional target metrics.
6. Literature review: verify actual publications referenced in source concept (black-box behavioural fingerprinting, token-efficient change detection, monitoring observatories and adjacent platforms); record bibliographic details, links, overlap, gaps and limitations. If network unavailable, mark unverified, do not invent entries or novelty claims.
7. Write SECURITY.md/threat model, data-flow and retention/design boundaries. Default to no external provider credentials or external scheduler. Define owner decisions list and release target hardware.

### Required files

`README.md`, `AGENTS.md`, `.gitignore`, `.env.example`, backend package/config/lock, `.github/workflows/ci.yml` initial checks, `docs/architecture/overview.md`, `docs/adrs/*.md`, `docs/security/threat-model.md`, `docs/research/protocol.md`, `docs/research/related-work.md`, `docs/traceability.md`, `docs/implementation-status.md`.

### Acceptance (FND-01 through FND-04)

- [ ] Fresh Python environment installs pinned deps and smoke/import plus unit test command works.
- [ ] Lint/type/test scripts execute; CI defaults are offline; environment example no credentials.
- [ ] Protocol declares comparisons, metrics, scenario labels, held-out boundary and known limitations; sources verified or labelled pending.
- [ ] ADRs record security/comparability/evidence decisions; no real spend or publish; license choice not assumed.

**Phase handoff:** repo tree, commands, ADR and owner decision list, actual smoke output. Stop.

## PHASE 1 — Offline simulator and research kernel

**Goal:** prove the core workflow can distinguish injected requirements failures from harmless variation under labelled fixture conditions without DB, UI, or live API. Estimated 5–8 days.

### Codex tasks

1. Implement typed immutable in-memory schemas for probes, contracts, execution plans, observations, features, comparisons and decisions with `schema_version`; strict validation and UTC IDs. Define probe suite loader (YAML safe parser plus JSON), no remote refs or code, size/capability validation.
2. Build deterministic simulator keyed by scenario/seed/probe/sample index; include baseline, unchanged, harmless paraphrase, missing/malformed JSON, structurally valid wrong values, wrong tool and arguments, wrong label, refusal, latency-only, transient/rate-limit, missing usage, mixed and sparse/config-changed controls. Simulator may implement a minimal HTTP OpenAI-compatible subset later; first use protocol interface. Keep detector ignorant of scenario ground truth.
3. Build normalized observation format/statuses and deterministic contract validators (JSON schema, required fields, field equality, allowed/expected label, tool name/args schema, length etc.); preserve strict parsing and error/not-applicable distinction. No execution of tools. Build typed structural/numeric/categorical features.
4. Implement initial comparison primitives: baseline/candidate eligibility, compatibility, minimum samples, effect sizes, binary Fisher test, Wilson rates/appropriate difference interval, permutation statistic for categories/numeric signals with fixed seed, Holm correction, practical thresholds, explicit insufficient/incompatible states and separate deterministic hard-failure policies. Use independent fixtures and record parameters; do not rely on composite score.
5. Create dev benchmark runner, shared comparator baselines (exact match, contract-only, feature threshold), ground-truth oracle file separate from detector inputs, metric calculator and deterministic serializable artifacts. Start with fixed sampling; no adaptive selection. Create reproducible demo command printing table/JSON with sample counts and reasons.
6. Implement unit/property tests for strict parsing, missingness, zero variance, one category, no change, low sample counts, different probe revisions, adjustment ordering, deterministic RNG, effect-only/no-significance and p-only/no-effect cases. Add fixtures for harmful vs benign/operational distinctions. Do not tune on held-out seeds.

### Required components

`domain/`, `simulator/`, `probes/`, `observations/`, `features/`, `contracts/`, `statistics/`, `benchmark/`, `examples/suites/`, `tests/unit/`. Commit synthetic fixture files, not giant generated logs. Use reusable engine functions for subsequent phases.

### Acceptance (RES-01 through RES-06)

- [ ] No credentials/network/DB needed to run vertical experiment from clean checkout.
- [ ] Same seed/defining inputs reproducibly produce same simulator payload and decisions (exclude explicitly non-deterministic metadata such as wall clock).
- [ ] Controlled invoice omission/tool/label failures identified; harmless wording does not become contract regression; operational-only and execution failures distinct.
- [ ] Incompatible/sparse/unsupported data abstains; transport failures excluded from semantic pass rate; counts visible.
- [ ] Statistical kernels tested against known cases; multiplicity, practical effect, uncertainty, seed and family metadata recorded.
- [ ] Dev benchmark emits measured numbers and raw denominators; no fake claims or held-out tuning.

**Phase handoff:** actual dev benchmark output, a known-change vs no-change example, analysis limitations, unit results. If experiment fails, fix before Phase 2. Stop.

## PHASE 2 — Database, authorization and control plane

**Goal:** persist versioned state and expose a safe typed API. Estimated 5–7 days.

### Codex tasks

1. Build PostgreSQL Compose dev/test services and SQLAlchemy repositories; implement Alembic migrations for projects, principals/memberships, tokens/sessions, endpoints/revisions, credential refs, suites/revisions, probe/contract revisions, runs/jobs, observations, feature/contract results, baselines and comparisons. Subsequent migrations add graph/incident/evidence/schedule. Use project-scoped foreign keys/queries, uniqueness, UTC, status checks, indexes, no secrets in immutable configs.
2. Create API startup config profiles, structured error envelope and request IDs, liveness/readiness, OpenAPI models, bounded pagination, safe validation. Version API `/api/v1`. Implement project CRUD within role scope; endpoint/revision and suite import/list/get; API returns sanitized metadata. Immutable edits create revisions with digest.
3. Implement auth bootstrapping (non-default generated/admin-provided secret in production), session or scoped token auth, hashed tokens with revoke/expiry, roles admin/editor/viewer and resource checks. Implement CSRF strategy for cookie-auth mutation, same-origin deployment and restrictive CORS. Dev/demo auth isolation with production refusing insecure mode.
4. Credential layer: reference-based external secret or encrypted-at-rest credential with key outside DB; store no raw provider key in user-readable fields, logs or error details. Maintain test sentinel; implement key rotation/revoke design. External network still disabled by default.
5. Create migration/integration fixture runner with disposable DB, transactional tests, cross-project isolation tests and schema upgrade test. Update docs with OpenAPI and revision policy.

### API initial endpoints

`/health/live`, `/health/ready`, `/api/v1/projects`, `/projects/{p}/endpoints`, `/endpoints/{id}/revisions`, `/projects/{p}/suites` (complete paths under prefix/project as appropriate), auth/session/token routes; confirm exact route contract in OpenAPI. Run/analysis endpoints implemented in next phases.

### Acceptance (CTL-01 to CTL-06)

- [ ] Fresh and upgrade migrations pass on real Postgres; rollback strategy documented; no destructive default reset.
- [ ] Endpoint/suite revisions immutable and digest changes when controlled settings differ.
- [ ] Authorized reads/writes work; all cross-project ID probes denied; viewer cannot mutate; revoked/expired token rejected.
- [ ] Secret sentinel absent from API responses, logs and database fields other than intended encrypted store; production does not accept demo auth.
- [ ] Malformed and oversized inputs, unknown fields and remote schema refs rejected predictably.
- [ ] API contract documented; prior research tests pass.

**Phase handoff:** OpenAPI, migration evidence, security test output, setup instructions. Stop.

## PHASE 3 — Execution plane, safe adapters and approved baselines

**Goal:** reliably run and record controlled experiments. Estimated 5–8 days.

### Codex tasks

1. Define `EndpointAdapter` capability/normalize interface; implement simulator adapter and a single OpenAI-compatible adapter with injectable HTTP client. Store safe normalized metadata and known/unknown capabilities. Use mocked external transport in tests. Keep real provider smoke opt-in (approval/allowed hostname/key/caps required).
2. Centralize external request egress: configured HTTPS allowlist/ports, no redirects, resolve and enforce safe destination/network policy including private/reserved/link-local/loopback IPv4/IPv6 and metadata addresses; test adversarial encodings/redirects/DNS handling. Separate explicit isolated simulator mode, no generic unsafe override. Timeouts, response size limits, no tool execution.
3. Implement transactionally queued jobs, leased claim/heartbeat/recovery, stable slot/sample IDs, idempotency keys, cancellation and bounded retries; enforce bounded attempts, retryable classes, backoff and concurrency. Persist each sample after call; document at-least-once billing risk after crash, no exactly-once provider claim.
4. Implement execution plans pinned to revisions, parameters and capabilities, request/response normalization, redaction with explicit omitted metadata, budget preflight/reservation and reconcile actual usage. All retries counted. Record unknown usage/cost honestly. Run state machine independent of decision. API and CLI skeleton for enqueue/status/wait/cancel.
5. Persist feature/contract outcomes using Phase 1 engines. Implement immutable baseline creation from eligible runs, approval/version pointer under transaction, review expiry/revoke, comparison compatibility classification, and safe sample/metadata access.
6. Implement worker recovery integration tests with lease expiry, parallel claims, duplicate idempotency, cancellation, rate limit, invalid/provider responses, budget exhaustion, redaction, missing usage, unsupported parameter and partial runs. Verify production refuses unauthorized network/weak settings.

### Acceptance (RUN-01 to RUN-08)

- [ ] Simulator runs enqueue durably, progress is visible, and worker persists all committed samples across restart.
- [ ] Duplicate idempotency key does not create duplicate run; competing worker claims prevent duplicate stored slots; expired lease recovered.
- [ ] Retryable errors bounded; auth errors not retried; cancellation and partial/budget statuses auditable.
- [ ] Atomic cap enforcement including retries/concurrency; no unapproved external call; estimated vs actual/unknown usage clear.
- [ ] External egress tests deny dangerous destinations, redirects and unsupported capabilities; no key leakage.
- [ ] Successful malformed output fails schema contract, transport failure is excluded; no executable tool action.
- [ ] Baseline cannot auto-promote, is pinned and approved; incompatible comparison reason available.
- [ ] Integration and security suites pass; optional real smoke either approved and measured or explicitly not run.

**Phase handoff:** durable baseline/demo run IDs, restart/budget evidence, adapter capabilities docs, known external smoke status. Stop.

## PHASE 4 — Contract and statistical analysis, policy gates

**Goal:** apply the research kernel safely to persisted run pairs and produce transparent release decisions. Estimated 4–7 days.

### Codex tasks

1. Add analysis service/repository interfaces over immutable samples, with pinned extractor/contract/analysis versions. Implement re-extraction path only where retained data permit. Persist typed effects, eligible counts, exclusion reasons, interval bounds, raw/adjusted p-values, test statistic and seeds, family/config details and decision explanation. Avoid NaN/Infinity serialization.
2. Distinguish same-config monitoring vs planned release comparison vs incompatible. Validate sample count and missingness, baseline approval/age, graph-independent required-contract coverage. Keep harmful and benign behaviour, operational changes and transport failures separate. Implement robust repeated-window suspected/confirmation logic with non-overlap and recorded monitoring look limits; no global p-value guarantee.
3. Version gate policy: critical hard-fail, statistical harmful regression, completeness/inconclusive, warning and pass as blueprint order; set fail-closed CI default for incomplete required coverage. Keep warnings distinct. Add policy configuration validation and deterministic reason codes.
4. Implement comparison run/retrieval API and CLI client; ensure authorized access, idempotency and version snapshot; support baseline/candidate selected by IDs, not moving latest. Store analysis metadata and report summary. Ensure no false health claim on non-significance.
5. Expand test cases for strict hard-fail with insufficient other coverage; sufficient no-change; harmless variation; planned model config update; incompatible probe/contract versions; failed executions; threshold edge cases; multiple test families; expired/revoked baseline; absent data; discovery and confirmation windows; seed replay.

### Acceptance (DET-01 to DET-06)

- [ ] Same pinned observations yield same decisions/effects within documented numeric tolerance.
- [ ] Correct gate outcomes: pass, warn, block, inconclusive; exact contractual reason and coverage recorded; no inappropriate safety inference.
- [ ] Typed comparison outcomes and compatibility details shown, including missingness, intervals and corrected statistical tests.
- [ ] Suspected vs confirmed cases use fresh non-overlapping eligible windows; empirical monitoring limitations documented.
- [ ] Critical contract policy works separately from population-level drift and transport failures.
- [ ] All previous tests pass; no model/semantic judge or adaptive probing added.

**Phase handoff:** persisted sample compare examples across all gate outcomes, statistical test outputs and API schema. Stop.

## PHASE 5 — Impact reconstruction, incidents, evidence and CLI

**Goal:** demonstrate the actual forensic workflow from detected regression to offline-verifiable evidence. Estimated 5–8 days.

### Codex tasks

1. Create versioned graph/migrations with typed direction `endpoint -> probe -> contract -> component -> workflow`; reject cycles, invalid edges and cross-project references. Define any-required-fails aggregate, coverage and unknown nodes, deduplicated multi-path traversal. Snapshot graph version per case. Add demo invoice/support/classifier workflow graph.
2. Create incident lifecycle, dedup key/direction and evidence links; support suspected/confirmed (monitoring), release-gate cases, execution/operational categories, acknowledge, resolve and dismiss with reason/audit. Current graph or baseline editing must not mutate prior cases. Impact wording reflects declared potential, not proven outage.
3. Implement per-project evidence ledger and transactional append/sequence/previous digest lock. Use versioned canonical JSON profile, deterministic hash fixtures, immutable app records and audit trail. Capture run definitions, retained observations, comparison results, decision, graph paths and case transitions. Redaction/retention represented explicitly. Never export credentials.
4. Implement portable bounded ZIP+manifest exporter, Markdown report and offline verifier. Validate byte hashes, manifest set, canonical sequence/chain, size, duplicate and unsafe paths, expected anchor optionally; self-consistent vs trusted-head verified distinguished. Do not extract unsafe paths. Add `replay` for supported included data with explicit unavailable/partial results. No network required for verify/replay.
5. Complete CLI (`demo`, suite validate/import, endpoint add, run start/status/wait/cancel, baseline create/approve, compare/gate, incident export, verify/replay), JSON machine output, authenticated API calls except offline verify/replay, predictable exit codes per blueprint. Add documented nonzero conditions and safe timeouts.
6. Create end-to-end demo orchestration: initialize synthetic project; approve baseline; run harmless scenario then regression; evaluate contract/impact; export and verify evidence; run gate with expected exit. CLI should be useful before dashboard. Test concurrency, corruption and cross-project access.

### Acceptance (EVD-01 to EVD-08)

- [ ] Exact expected demo dependency paths, duplicates removed; unknown/unmapped shown separately and graph revisions frozen.
- [ ] Incident creation/dedup/lifecycle audit records and evidence links persist; changed graph does not change old impact report.
- [ ] Concurrent ledger append does not fork sequence; stable canonical fixture reproducible; one-byte mutation detected.
- [ ] Verifier rejects path traversal, duplicate entries, invalid/oversized manifest, extra files, broken sequence/links and wrong expected head; unanchored bundle not asserted authentic.
- [ ] Export contains no sentinel secret; redaction/retention limitations and replay availability visible.
- [ ] Offline replay validates supported retained data without external API; verify and replay distinct.
- [ ] CLI pass=0, block=2, inconclusive=3, unexpected=4, warn=5; flags/stdout JSON tested; timeout handled.
- [ ] Clean demo generates a real case and verified bundle using simulator only; previous tests pass.

**Phase handoff:** demo bundle, verifier/replay outputs, graph report, CLI test results. Stop.

## PHASE 6 — Dashboard and developer experience

**Goal:** build an original, professional engineering interface based on actual backend contracts; no fake metrics. Estimated 5–8 days.

### Codex tasks

1. Establish React/Vite/TypeScript strict project, Tailwind tokens, accessible components, responsive layout, typed API client (generate from OpenAPI or single validated client), auth/session and project navigation. Preserve backend server authorization; never store raw secrets in frontend state persistence. Use original design, avoid copying proprietary platforms.
2. Implement overview (statuses with unknown/operational/behavioural distinctions and sample freshness), endpoint detail/revisions, suite/probe lab, run preview/queue/progress/cancel, baseline create/approve UI.
3. Implement comparison page with compatibility banner, sample counts/exclusions, rate/interval and distribution charts, exact feature effects, corrected results and policy explanations. Show `not available` and explanatory reasons, not fake zeros. Charts label units, baseline/candidate and sample sizes. Keep raw content escaped.
4. Implement incident detail: timeline, failed contract table, redacted evidence side-by-side, dependency paths/graph and accessible table, affected vs unknown scope, acknowledgement/resolution and export. Add policies/settings and audit views within roles. Schedule config UI wired in Phase 7; don't present inert controls as working.
5. Provide synthetic demo seed and guided quickstart, visible demo status. Design no-key local startup; loading/empty/error/permission/expired session states, polling with backoff, keyboard focus, visible labels, readable charts, no misleading status percentages.
6. Implement frontend unit/component and Playwright E2E tests against isolated real backend + simulator: load demo, run baseline/candidate, compare, view incident/graph, export and verify, handle permission and failure cases. Build and visually inspect desktop and narrow widths; record actual screenshots if appropriate, not fabricated screenshots.

### Acceptance (UX-01 to UX-05)

- [ ] Real endpoints and real persisted demo data drive all displayed metrics; no placeholder/fabricated observations dressed as actual.
- [ ] User completes main flow without hidden CLI steps (or explicit documented setup); correct loading/errors/permission states; export works.
- [ ] Comparison clearly communicates compatibility, sample uncertainty, gate policy, missing data and operational vs contract states.
- [ ] Graph and table explain impacted/unmapped scope; safe output rendering and accessible status colors/text.
- [ ] Typecheck/lint/build/components/E2E pass; desktop/narrow layout visually checked with evidence.

**Phase handoff:** screen walkthrough, actual E2E results, remaining UX issues; screenshot evidence if available. Stop.

## PHASE 7 — Scheduling, CI release integration and operational hardening

**Goal:** turn the local preview into a reliable self-hosted installation. Estimated 5–8 days.

### Codex tasks

1. Implement durable schedules/migrations/scheduler entrypoint, UTC slot uniqueness, interval/run expiry, overlap policy and missed-slot behavior; off by default for external providers. Ensure each slot creates at most one run and confirmation windows are measured/ordered. Respect configured caps and disabled/expired baseline.
2. Add API/UI schedule management, safe audit and monitoring freshness. Add CI example that runs `flightrec gate` with scoped secret token, bounded timeout, explicit mapping for pass/block/warn/inconclusive, safe summary artifact. No privileged export in CI default; don't publish or run external jobs automatically. Document GitHub Actions example and local test.
3. Harden Compose deploy profiles, non-root images, persistent volumes, production auth/config validation, reverse proxy/TLS instructions, no exposed Postgres in production, health checks, migration command, controlled network egress and graceful shutdown. Pin build dependencies/images and document platform requirements; keep demo isolated.
4. Implement app structured logs and metrics for queue, lease, attempts, run time, budgets, eligible rate, baseline freshness, ledger failure, DB and incident counts. No secrets/raw model payloads, no unbounded high-cardinality metrics. Document alerting/runbooks.
5. Implement **retention behavior**: authorized deletion/expiry of configured raw/redacted payloads with audit/tombstone and immutable metadata as permitted, no retaining expired payloads in report caches; replay/export explicitly limited. Document backup retention and deletion boundary; validate sensitive data not persisted if off. Include key rotation/revoke and restore procedure.
6. Write database backup/restore script and run a non-destructive test in separate database; verify evidence head/replay and record duration/RPO assumptions. Document migration deploy/rollback strategy, known operational limits and provider troubleshooting. Perform workload smoke and capture actual results.
7. Add CI checks across backend/frontend, disposable Postgres service, migration, security/dependency/container scans, E2E smoke as feasible. Mark unavailable scans/checks clearly and avoid fake green. Production deploy/push remains owner-approved only.

### Acceptance (OPS-01 to OPS-07)

- [ ] Scheduler slot dedup verified across restart/concurrency; scheduled external calls off by default; respect budget and overlap policies.
- [ ] CI gate example tested locally/offline; block/inconclusive fails default, warning handling explicit, no secret/artifact leak.
- [ ] Demo and production profiles documented; prod refuses insecure settings, restricted network/ports and non-root configuration verified.
- [ ] Health/readiness, structured metrics/logging validated; secret sentinel absent.
- [ ] Retention expiry/deletion and unavailable replay behavior tested; unauthorized delete blocked; redaction and export rules documented.
- [ ] Backup/restore drill succeeds in isolated DB; verify restored head and replay; record actual timing and rollback limits.
- [ ] CI/test command matrix complete; actual workload, dependency and security test results recorded.

**Phase handoff:** release-candidate compose/setup, scheduler/CI evidence, backup restore evidence, operation runbooks. Stop.

## PHASE 8 — Evaluation, attack-surface review and release gate

**Goal:** validate all production claims and finalize a release candidate. Estimated 5–10+ days depending on findings. No deployment/publication without owner approval.

### Codex tasks

1. Audit traceability matrix against blueprint definition of done, phase checks and non-goals. Identify gaps, remove unused mocks/TODOs, fix critical bugs/regressions, ensure documentation matches actual code and commands. Inspect dependency locks, licenses and container configuration. Run fresh-clone install/migration/demo in clean environment.
2. Freeze benchmark protocol, implementation version, features, thresholds, sample plan, development/holdout seeds and evaluation units before held-out run. Execute independent control/change scenarios and all comparator ablations on matching inputs; report raw confusion matrices, precision/recall/F1, false confirmed incident rate per unchanged unit, delay with misses, impact precision/recall, coverage/abstentions, API calls/tokens/runtime, confidence intervals across independent seeds. Separate benign/operational results. Record actual test hardware, durations and artifacts. If target missed: report honestly, revise only on development data, obtain new holdout for retest.
3. Run workload target tests from blueprint with documented fixture size and hardware; measure API p95, queue recovery, duplicate count, DB/storage growth as practical. Validate backup restore target and migration smoke. No performance claims for unrun load.
4. Security review: project isolation all routes incl export/schedule; secret sentinel across logs, manifests, errors, source; SSRF defense and network egress in deployment; token revoke/session/CSRF; safe schema/ZIP/output rendering; oversized inputs/quota/cancellation; container/dep scan; retention and deletion. Test known malicious fixtures locally. Document unresolved findings by severity. High-severity or integrity bugs block release.
5. Perform full E2E demonstration from clean setup; export bundle, independently verify and replay, check expected CLI/CI exit codes. Run all defined tests/lint/type/build/migrations; include exact evidence summary and known limitations.
6. Deliver README launch steps, architecture, API/CLI, security model, privacy/retention, config reference, backup/restore, troubleshooting, research report/protocol/limitations, benchmark reproduction, changelog, third-party notices and owner-confirmed license/release policy. Create release candidate tag/notes only if explicitly authorized.

### Acceptance (REL-01 to REL-07)

- [ ] Clean offline demo and verification/replay from provided instructions; all three workflows represented.
- [ ] Controlled held-out benchmark meets predeclared thresholds or documented miss blocks relevant claims; measured uncertainty and coverage included. Do not state novelty or superiority without evidence.
- [ ] Test/scan/migration/build/E2E checks passed with results; release blockers resolved or accepted only by owner where safe.
- [ ] Workload and backup/restore targets measured; deviations explicitly documented; no unresolved high-severity/security/evidence flaw.
- [ ] Production deployment/auth/credential/egress/retention/runbooks verified; no external costs or deploy without approval.
- [ ] Complete deliverable docs and license decision; package version/commit pinned; synthetic fixtures only.
- [ ] Owner receives release checklist and independently approves any publication or deployment.

**Final phase handoff:** actual benchmark table, test matrix, clean-demo instructions and bundle, production deployment guide, limitations and release recommendation (go/no-go). Stop.

---

## 4. Cross-phase end-to-end test matrix

| Case | Expected semantic result | Primary phases |
|---|---|---|
| Unchanged endpoint and same-config baseline | No observed harmful change; policy pass only with required coverage | 1,4,8 |
| Harmless wording | No application contract regression; behavioural warning only if threshold/policy requires | 1,4,8 |
| Missing JSON field or malformed output | Eligible transport response fails deterministic contract | 1,3,4 |
| Wrong valid JSON field value | Schema may pass but expected-value contract fails | 1,4 |
| Wrong tool/args | Contract fails; tools never executed | 1,3,4 |
| Classification regression | Correct label contract fails and expected workflow path affected | 1,5 |
| Latency-only | Operational classification; no invented semantic failure | 1,4 |
| Provider timeout/rate limit | Bounded retry; excluded semantic sample; partial/inconclusive if coverage inadequate | 3,4 |
| Missing usage | Unknown usage reported; hard call/token cap respected | 3 |
| Probe or contract version changed | Incompatible unless both sides reanalysed under explicit compatible same definitions | 2,4 |
| Planned endpoint revision | Declared release comparison with safe differences; no unexplained drift claim | 3,4 |
| Budget exhausted | Stops, state/counters recorded, no misleading completed gate | 3,7 |
| Concurrent queue workers/cancel/crash | Recovery, no duplicate stored slot; documented repeat-billing risk | 3,7 |
| Concurrent ledger append | Single ordered chain, no fork | 5 |
| Tampered bundle / unknown external anchor | Integrity fails if altered; otherwise self-consistency only without anchor | 5,8 |
| Unsafe ZIP/schema/model output | Rejected/bounded/escaped; no external ref or tool execution | 2,5,6,8 |
| Cross-project IDs/token expiry | Authorization denies; no leaked content | 2,3,5,7,8 |
| Egress private/link-local/redirect | Request refused under configured policy, including IPv6/DNS scenarios | 3,7,8 |
| Expired/removed payload | Replay unavailable/partial, omission disclosed; no resurrection from export cache | 5,7 |
| Restore isolated backup | Records and verifier head preserved; recorded recovery time | 7,8 |

## 5. Suggested phase report and owner review template

Codex should write each report in `docs/status/phase-N.md` and summarize in chat. The following is a template, not a completion claim.

```markdown
# Phase N report
- Status: PASS / BLOCKED / IN PROGRESS
- Commit or working-tree reference:
- Scope completed:
- Files added/changed:
- Important decisions and ADR links:
- Requirement IDs satisfied:

## Actual validation
| Command | Exit code | Result | Evidence path or concise output |
|---|---:|---|---|

## Acceptance criteria
- [ ] criterion (test or evidence)

## Not run / limitations
Reason, consequences, exact steps to verify.

## Manual demonstration
Clean setup, inputs, expected outputs, and cleanup.

## Risks / follow-ups
Severity and blocking status.

## Next phase prerequisites
Owner decisions; no next-phase implementation yet.
```

Review the changes, tests and failures; run the provided smoke/demo yourself before moving on. If a test is unavailable, explicitly decide whether verification can be deferred; do not accept a claimed production release with essential security, reliability, statistical or evidence checks missing.

## 6. Release scope guardrail and future backlog

Keep v1 to one self-hosted installation and one approved live provider plus simulator; fixed probes; deterministic validators; no paid semantic embeddings, autonomous actions, production traffic capture, SaaS multi-tenant billing or automatic model rollback. Future backlog items need a separate spec and acceptance criteria: provider conformance suite, external signatures, adaptive probes and sequential methods, richer semantic signals, webhooks, OIDC, scaling and cloud deployment. Do not implement them during Phases 0–8 unless the owner deliberately revises scope.

## 7. First message to send Codex now

After both files are placed in the repo, send the master prompt and the following:

```text
Implement Phase 0 only. I want a production-quality, independently testable
foundation, not a dashboard-first prototype. Inspect the current repo, choose
safe reversible defaults, scaffold the modular monolith, document exact
toolchain/check commands and establish the research protocol, ADRs, security
boundaries and traceability. Keep external providers disabled and use
synthetic data only. Run all available foundation checks and return the phase
report with actual results and blockers; stop before Phase 1.
```

**Execution rule:** the working proof is always more important than the number of features. Do not advance until the current phase has verifiable evidence or a clearly approved exception.
