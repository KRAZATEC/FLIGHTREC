# FLIGHTREC — Production Blueprint

**AI Endpoint Forensics & Release Intelligence**

> Know what changed. Understand what broke. Preserve the evidence.

**Version:** 1.0 planning baseline | **Date:** 2026-12-24 | **Status:** Proposed implementation specification, not a completed product or validated research result.

Companion document: `FLIGHTREC - Phase-wise Codex Implementation.md`. The original user-supplied FLIGHTREC concept is the product foundation. This revision makes implementation, measurement, reliability, privacy, and operational decisions explicit. Defaults below are proposed and can be changed through documented architecture decisions (ADRs).

## 1. Executive decision

Build FLIGHTREC as a self-hostable, independent black-box regression investigation system for AI endpoints. It continuously or on demand runs versioned synthetic probes against an endpoint, compares observations with a compatible approved baseline, evaluates application requirements, maps failures to registered workflows, and produces a portable evidence package that can be verified and re-analysed offline.

Do **not** position it as a generic AI observability dashboard, model identity authenticator, provider-internal change detector, or replacement for application traces. The product can demonstrate observed changes under controlled conditions; it cannot prove a model was replaced or infer a hidden provider release from black-box outputs alone.

### Product promise

| Question | FLIGHTREC output |
|---|---|
| Did endpoint behaviour change? | Feature-level effect sizes, uncertainty, comparison validity and evidence references |
| Did an application requirement break? | Deterministic contract evaluation and baseline/current rates |
| What might be affected? | Registered dependency paths, affected scope and missing coverage |
| Is this release acceptable? | Explicit policy result: pass, block, warn, or inconclusive |
| Can I verify it? | Portable manifest, recorded observations where retention permits, hashes, versioned analysis and offline verifier |

### What changes from the original proposal

1. **Make a forensic case, not a drift score, the unit of value.** An incident has a comparable baseline, candidate window, failed requirements, impact paths and decision trail.
2. **Separate behavioural drift, contract regression, operational degradation and execution failure.** Transport errors must never silently become failed model contracts.
3. **Make baseline approval explicit.** Immutable baselines and versioned comparison conditions prevent silent baseline contamination; a new baseline is a reviewed promotion, not an automatic moving average.
4. **Add a release-gate product surface in the first release.** A CLI plus CI integration makes the product usable without opening the dashboard.
5. **Use deterministic fixtures first.** A controlled simulator with hidden ground truth validates the entire pipeline offline, before paid calls or visual polish.
6. **Use bounded statistical claims.** Fix per-family hypotheses, practical thresholds, minimum sample sizes, multiple-testing and repeated-look handling; provide an abstention outcome.
7. **Make evidence honestly verifiable.** A hash chain detects alteration relative to a trusted head, not every malicious rewrite. Exports distinguish redaction, omitted content, integrity and provenance.
8. **Budget and isolate external calls.** Strict endpoint egress rules, secret references, retries, cancellation, leases and spend caps are P0 foundations.
9. **Keep research methodology independent of UI.** Publish separately reproducible datasets, benchmarks and limitations; no invented accuracy or cost claims.
10. **Ship a focused self-hosted product first.** Do not incur SaaS infrastructure, billing, full collaboration or multi-provider complexity before the workflow is proven.

## 2. Users, use cases and product boundaries

**Primary user:** AI application engineer owning a structured-output extraction pipeline, classifier or tool-using assistant. Secondary users: ML platform/reliability engineers and researchers comparing hosted endpoint behaviour.

### Core jobs

- Before release: run a candidate configuration against an approved baseline and obtain a release decision with actionable reasons.
- During operation: schedule inexpensive synthetic tests, confirm suspicious changes, and investigate a persistent regression.
- During incident review: compare evidence side by side, identify registered downstream workflows, export a reproducible investigation, and acknowledge/resolve it.
- During research: replay captured observations using pinned algorithms and evaluate against labelled simulator scenarios.

### Non-goals (v1)

No production traffic interception, prompt playground, arbitrary script evaluation, autonomous tool execution, automatic rollback, model retraining, latent model-weight inference, benchmark leaderboard, full distributed tracing, real-user PII ingestion, unrestricted endpoints, SaaS billing, SSO, or claims of guaranteed detection. Do not automatically change a provider or production configuration. Do not compare configurations as if they were identical. No semantic LLM judge or paid embedding API in v1.

## 3. Scope, milestones and priorities

| Release | Required capabilities | Exit gate |
|---|---|---|
| R0 Research vertical slice | Simulator, versioned probes, baseline/candidate data, deterministic contracts, offline comparison and evaluation | Reproducible known-change experiment and no-change control |
| R1 Developer preview | Local database, provider adapters, durable runs, evidence export/verify, CLI, impact paths | End-to-end demo without credentials; optional live endpoint smoke |
| R2 Production-ready self-hosted v1 | Dashboard, auth, project isolation, scheduling, CI gate, policy, budget enforcement, operational hardening, tested backup/restore | Acceptance tests and security/reliability checklist pass; documented limits |
| R3 Later | More connectors, adaptive probing, richer integrations, signed external anchors, advanced access controls and enterprise deployment | Separate design and validation |

**Initial deployment boundary:** one self-hosted installation, one operator/admin and project-scoped viewer/editor roles if multiple local users are configured. All data tables are project-scoped even in a single-operator install. No hosted multi-tenant promise. Start with one approved external OpenAI-compatible endpoint adapter and a local simulator. Explicitly record adapter capabilities. Expand to other APIs only through contract-tested adapters.

**Showcase workflows:** invoice extraction (strict JSON schema, fabricated records), support routing (expected tool name and argument schema; never execute tools), and category classifier (enum membership and known expected label). Include a harmless paraphrase case and latency-only incident alongside true regressions.

## 4. System architecture

Use a modular monolith backend with a separately started worker process using the same package and database. PostgreSQL is the durable system of record and v1 job queue. No Redis, broker, Kubernetes, or microservices required initially.

```mermaid
flowchart TD
    UI[Web dashboard] --> API[FastAPI control plane]
    CLI[CLI and CI] --> API
    API --> DB[(PostgreSQL)]
    S[Scheduler] --> DB
    W[Worker with job leases] --> DB
    W --> A[Approved provider adapter]
    A --> E[Simulator or allowlisted API]
    W --> O[Observation normalizer and redactor]
    O --> F[Feature and contract engines]
    F --> C[Versioned statistical comparison]
    C --> I[Impact and release policy]
    I --> L[Evidence ledger and incidents]
    O --> DB
    L --> DB
    L --> X[Export bundle and offline verifier]
```

### Recommended stack and tradeoffs

| Layer | Decision |
|---|---|
| Backend | Python 3.12 candidate, FastAPI, Pydantic, SQLAlchemy 2-style ORM, Alembic; verify supported versions at setup, pin a lockfile |
| Database and queue | PostgreSQL, transactional job reservation and leases; worker/scheduler use same code; no in-memory queue for released features |
| Frontend | React, TypeScript strict mode, Vite, Tailwind, React Flow for impact paths, Recharts for distributions/trends |
| Analytics | NumPy, SciPy; implement deterministic feature extractors and test statistics as pure functions; NetworkX for explicit graph traversal if justified |
| CLI | Python Typer (or argparse if avoiding a dependency); API client, demo, run, gate, export, verify, replay |
| Validation | JSON Schema with pinned draft and offline resolver; declarative validators, not dynamic executable code |
| Files and evidence | PostgreSQL stores metadata, redacted structured observations and versioned analysis; portable ZIP+JSON/NDJSON export. Introduce private blob storage only when measurement warrants it |
| Auth | Self-hosted credentials or generated scoped API tokens; password hashing using a vetted library, secure server sessions, project authorization; no hand-rolled crypto |
| Infrastructure | Docker Compose for local/self-hosted operation; production reverse proxy/TLS, non-root containers, mounted persistent database volume; GitHub Actions for tests |
| Quality | pytest, property-based tests where helpful, PostgreSQL integration tests, Ruff, mypy/pyright, Vitest, Playwright, formatter, dependency and container scan |

Do not select exact dependency versions from this planning document; use official supported versions, record lockfiles and validate compatibility. ADRs record rationale, alternatives, constraints, reversibility and migration implications.

### Suggested repository layout

```text
flightrec/
  README.md                     # quickstart + product limits
  LICENSE                       # selected by project owner
  AGENTS.md                     # stable coding/verification instructions
  docs/{architecture,adrs,api,research,operations,security}/
  backend/
    pyproject.toml
    flightrec/
      api/                      # endpoints, schemas, auth, errors
      domain/                   # types, policies, state transitions
      db/                       # repositories, migrations, transactions
      endpoints/                # capability descriptors, adapters, egress
      probes/                   # versioned definitions and execution plans
      runner/                   # queue, workers, leases, budgeting
      observations/             # normalization, redaction, storage
      features/                 # pure versioned extractors
      contracts/                # declarative deterministic validators
      statistics/               # baseline, comparison, decisions
      impact/                   # graphs and path explanations
      evidence/                 # canonicalization, export, verification
      incidents/                # investigation lifecycle
      scheduler/                # due slots, overlap/deduplication
      cli/                      # user and CI commands
      simulator/                # reproducible endpoint scenarios
    tests/{unit,integration,security,fixtures}/
  frontend/src/{app,features,components,api,styles}/
  benchmark/{protocol,scenarios,runner,results}/
  examples/{demo,suites,workflows,ci}/
  infra/{compose,proxy}/
  .github/workflows/
```

Use dependency injection at I/O boundaries; domain algorithms do not import FastAPI, database or provider clients. No provider-specific branching in contract/statistics modules; normalize into a provider-independent observation schema.

## 5. Domain model and data invariants

All IDs are UUIDs unless otherwise justified, timestamps UTC, immutable revisions carry creation actor/time, and mutable records have explicit states. Use project-scoped foreign keys/authorization checks and indexes on project, state, created time, and scheduled time as appropriate. Database migrations are tested against fresh and upgraded databases.

| Entity | Key fields and invariants |
|---|---|
| Project, Principal, Membership | Project ID, role; server derives permitted project from token/session, never trusts client project ID alone |
| Endpoint, EndpointRevision | Logical identity; approved provider/base URL/model ID, adapter capabilities, safe settings, credential reference, revision digest; never store keys in revisions or export |
| ProbeSuite, SuiteRevision, ProbeRevision | Pinned revision references, prompt/messages, expected contract revisions, parameter overrides, repeats, max tokens; synthetic fixtures only; no executable code |
| ContractRevision | Validator type, schema/expected values, severity, threshold, missing-data policy; immutable; versioned independently of probe |
| ExecutionPlan, Run, Job | Run kind baseline/candidate/confirm/release, idempotency key, resolved revision IDs, planned slots, budget snapshot, state, progress, timestamps; one durable job per run |
| Observation | Run/probe/sample index unique, attempt metadata, status, redacted response and permitted metadata, provider-reported usage, latency, finish reason, validation/parse status; no secret headers |
| FeatureResult / ContractResult | Observation reference, extractor/validator revision, typed value/status/reason, evidence pointer; immutable derived outputs |
| Baseline | Compatible fingerprint, approved observation/run IDs, distributions, valid sample count, approved by/at, expiry/review metadata; immutable evidence; explicit approved/superseded/revoked states |
| Comparison | Baseline/current IDs, comparison kind, compatibility reason, analysis revision, sample/invalid counts, family/feature effects, CIs, raw and adjusted p-values where applicable, verdict |
| GraphRevision | Workflow, component, contract, probe, endpoint references and typed directed edges; frozen snapshot for incident impact |
| Incident | Stable fingerprint for deduplication, type/severity, primary comparison, affected paths, state, last-seen, acknowledgement, resolution notes |
| EvidenceRecord | Project ledger sequence, record type, canonical body, previous hash, record hash, schema version, associated IDs, timestamp; append only through application |
| Schedule, Budget, AuditEvent | Timezone/slot, overlap policy, maximum calls/tokens/cost estimate, usage counters, actor/event details; no secrets or raw sensitive payloads |

### Observation status semantics

`ok`, `transport_error`, `rate_limited`, `timeout`, `provider_error`, `cancelled`, `budget_exhausted`, `invalid_response`. A successful response with malformed JSON or wrong tool selection is still an `ok` transport observation and may fail contracts. `invalid_response` is an adapter/protocol decoding failure and is handled separately. Record finish/token-limit reasons and define whether truncated outputs are eligible per contract. No missing values converted to zero. Record attempted, successful, valid, excluded and failed counts per probe. Severe missingness/failed execution can make behavioural comparison inconclusive even when other samples succeeded.

### Configuration comparability

Store deterministic digests over resolved probe and contract revisions, suite, endpoint revision, provider/adapter version, model identifier, known generation (temperature/top_p, max output tokens, seed if supported, tools/response format), feature and analysis versions, region/routing metadata if exposed, and sampling plan. Store run window timestamps; unknown provider settings remain `unknown`, never inferred. API compatibility must classify:

- **Same-config monitoring:** compare the same approved endpoint configuration and pinned test/signal definitions; changed visible identity marks a separate planned comparison.
- **Planned release comparison:** intentionally permit a nominated candidate endpoint revision; hold test and analysis conditions fixed; report all intended setting differences and label result as candidate-vs-baseline, not unknown drift.
- **Incompatible:** probe/contract, extractor, sampling or other required controls changed and no declared compatible re-analysis exists; abstain and explain. Re-extract both sides from retained observations when possible rather than mixing extractor versions.

Do not silently modify observations after ingestion or silently use the latest baseline. Baseline approval requires sufficient eligible samples and no unresolved critical contract failures unless an explicitly documented exception is accepted. New approval supersedes the active pointer transactionally; keep old snapshots.

## 6. Probe lab and runner

### Declarative suite example (illustrative)

```yaml
schema_version: 1
name: invoice-extraction
probes:
  - id: synthetic-invoice-01
    messages:
      - role: system
        content: Return only JSON matching the requested invoice fields.
      - role: user
        content: 'Invoice DEMO-0042, amount 1200, currency INR, due 2027-01-15.'
    parameters: {temperature: 0, max_output_tokens: 200}
    repetitions: 30
    contracts:
      - type: json_schema
        severity: critical
        schema:
          type: object
          required: [invoice_number, amount, currency, due_date]
          additionalProperties: false
          properties:
            invoice_number: {type: string}
            amount: {type: number}
            currency: {type: string, enum: [INR]}
            due_date: {type: string, format: date}
      - type: json_field_equals
        severity: high
        path: /invoice_number
        expected: DEMO-0042
```

Validate size, provider capability support, parameter bounds and schema complexity before enqueueing. No remote `$ref`, arbitrary validators, user code, external tools or network side effects. Only send intentional synthetic payloads to the chosen provider; do not treat untrusted endpoint output as instructions. Make prompt authoring and token/usage estimates visible before running. Seeds may control the simulator but do not promise deterministic external model output.

### Execution lifecycle

`queued -> running -> completed | partial | failed | cancelled | budget_exhausted`. A report decision is separate from these states. Job lease/heartbeat prevents overlapping workers; expired lease can be reclaimed. Use stable unique run/sample IDs and transactions for deduplication, not an assertion of exactly-once external API billing (a crash after a provider call may require a repeat). Persist each completed sample promptly. Define retryable errors (bounded exponential backoff and jitter, honour provider retry hint, never retry auth errors), attempt caps, connect/read/total timeouts, cancellation between calls, and maximum in-flight calls per installation/endpoint.

Budget accounting: preflight conservative maximum call/token limits; reserve per-run or per-attempt budget atomically before execution, including retries; reconcile actual usage when provider returns it, label unknown estimates; reject a run without a configured call/token cap. A dollar estimate depends on a user-maintained price configuration, currency and provenance; it is not a guarantee of billing. Stop and surface `budget_exhausted` rather than silently reducing sample size. Never enable external scheduling by default. Scheduler materializes each UTC slot once using a unique schedule/slot key; use skip-overlap and documented missed-slot behavior.

## 7. Behavioural fingerprint and contracts

V1 signals should be interpretable, small and inexpensive; version each extractor and record applicability. Do not append one unexplained stability percentage.

| Signal | Data type | Purpose |
|---|---|---|
| Response text length / output token count | Numeric (usage may be missing) | Behaviour/usage; track separately |
| Strict JSON parse success | Binary | Detect format break; do not repair outputs before evaluating |
| Root type and required field presence | Categories/binary | Structural fingerprint |
| Label/tool name and count | Categories/numeric | Stable classification and tool-selection patterns |
| Refusal indicator | Explicit provider signal or versioned rule, with unknown | Avoid conflating unsupported detection with no refusal |
| Finish reason/truncation | Category | Distinguish response completion conditions |
| Latency, timeout and error rate | Operational | Separate operational investigation |

Contracts return `pass`, `fail`, `not_applicable`, or `error`, with reason codes and precise paths where available. Required contract absent/unsupported must not receive `pass`. Built-ins: strict JSON schema (including explicit format checking if requested), required/forbidden field, exact field equality, permitted label, expected label, tool name, tool argument schema, maximum length. Preserve raw-as-received eligible payload before any parsing transformation, subject to redaction/retention. Use an offline deterministic text normalization only where the contract explicitly declares it. Never invoke nominated tools. Semantic embeddings and fuzzy validators are post-v1 experiments, pinned local model with license/availability recorded and separate comparison family.

## 8. Detection and decision specification (v1)

### Principle

An alert requires a compatible comparison, valid data, practical significance, uncertainty handling and a policy. A non-significant result is not proof of equivalence or safety. A strict deterministic critical contract failure can block a release immediately under a separately explicit policy; it does not automatically establish population-level statistical drift.

### Analysis plan

1. **Validate** compatibility, eligible denominator, independent sampling assumptions, invalid/missingness threshold and baseline status. Starter default: at least 30 eligible samples per monitored probe in baseline and candidate; consider this a guardrail, not a claim of adequate statistical power. Plan sample sizes per minimum effect and pilot variability before research/release; expose per-probe result `insufficient_data` if unmet. A small local demo may use a separately labelled fixture policy.
2. **Estimate effect**: report candidate minus baseline contract rate (percentage points), proportion/category changes, numeric median differences and distribution distance where applicable. Include sample counts and sign/direction.
3. **Test compatible signals**: use a predeclared two-sided Fisher exact test for independent binary outcomes; use permutation tests with deterministic RNG and recorded draw count for categorical distribution distance and numeric energy-distance/statistic. For contract rates report Wilson intervals per group and a suitable independent difference interval (e.g. Newcombe); use a preregistered bootstrap if appropriate and the independence assumption holds. Report zero-variance/degenerate cases and missing data explicitly.
4. **Adjust multiplicity**: define a fixed hypothesis family for a suite/window, include all eligible tested probe-feature hypotheses, use Holm adjustment at alpha 0.05 default. Keep unadjusted and adjusted values, family membership, planned features and reasons for untested features. Tests with inappropriate assumptions become descriptive/inconclusive, not artificial zeros.
5. **Apply practical effects**: each signal has typed, predeclared threshold. Candidate defaults: absolute binary or contract pass-rate shift of 10 percentage points; per-category distribution distance threshold 0.15 (total variation); numeric length relative median change 20% with absolute floor and zero-denominator handling; thresholds are provisional and calibrated via simulator/pilot. Require adjusted p <= alpha AND effect threshold for a statistical drift flag. For application regression, require a harmful direction for a contract; for benign changes label behavioural-only drift if thresholds are met.
6. **Handle repeated looks**: v1 scheduled monitoring uses predeclared non-overlapping discovery windows and a fresh confirmation window. Mark discovery as suspected; confirm a matched direction/effect with configured policy. Record multiple schedule looks and empirical false-incident rates; Holm controls only its defined family, not every repeated look over time. Do not market a global false-alarm guarantee. For formal longitudinal inference introduce a preregistered alpha-spending/always-valid strategy later.
7. **Summarize** using typed verdicts, most important signals, effect/uncertainty, explicit gate policy and reasons. Record algorithm version, RNG seed, test config, sampled IDs and artifacts. No composite drift score as the principal gate.

Correlation from caching, adaptive routing, repeated prompts, temporally clustered calls, or repeated user input can violate simple independent tests; record batch/time/seed metadata when exposed, inspect dependence in research, and use grouped/blocked resampling or abstain where assumptions fail. Compare like-to-like per probe; do not pool heterogeneous prompts as independent replicas of one prompt. Compare multiple probe families via declared adjustment and summarize with known coverage.

### Release policy semantics

Rule ordering is deterministic: incomplete/incompatible/expired baseline or missing required coverage -> `inconclusive` unless a separately sufficient, explicit critical hard-fail rule already triggers -> `block`; validated critical hard-fail or confirmed harmful change -> `block`; behavioural-only/operational issue above warning threshold -> `warn`; only a complete eligible check satisfying all required rules -> `pass`. Policy records contracts, severity, minimum coverage, max baseline age, thresholds and whether discovery or confirmed findings are sufficient. V1 default CI fail-closed on inconclusive; allow a separately documented warn policy for exploratory jobs. `pass` means this policy did not observe a blocking issue, **not** proof of equivalence. Support an explicit equivalence design later if required.

Example CLI exit codes: 0 pass or non-gate command success; 2 block; 3 inconclusive; 4 unexpected execution/config error; 5 warn (CI may explicitly map to nonblocking). JSON output includes decision, reasons, incident/report IDs, counts and version. Never silently turn warning into pass.

## 9. Impact intelligence and investigations

Use a versioned directed graph with edges `endpoint -> probe -> contract -> component -> workflow` in the traversal direction from causes/evidence to dependencies. Validate typed edge combinations and project membership, reject cycles in v1, deduplicate and retain multiple paths. A contract can depend on multiple probes; define aggregation rule (`any_required_fails` initial default) and maintain known coverage. Reachability means **potentially impacted** based on declared dependencies, not causal proof or confirmed live outage. Show `affected`, `not observed affected` and `unknown/unmapped` distinctly; never claim untested workflows are healthy. Record graph revision and paths in the incident; edits do not retroactively modify prior cases.

Investigation lifecycle: `suspected -> confirmed -> acknowledged -> resolved` (or `dismissed` with reason; reopen as new event linked to case). Distinguish provider failure, behavioural drift, contract regression, operational regression and release comparison. Deduplicate by project/endpoint/baseline/contract-or-feature/direction and active incident policy. Acknowledge or resolve without deleting the immutable comparison/evidence. Expose first/last observed, affected counts with denominator, confidence limitations and exact probe/contract evidence.

## 10. Evidence ledger and portability

Keep evidence separate from audit logs and derived dashboards. Store immutable observations where allowed, explicit redaction metadata, derived outputs with version, approval records, comparison decisions and case history. Canonical serialization must have defined UTF-8 bytes, sorted keys, numeric handling (no NaN/Infinity), timestamp representation and schema version; use a tested canonicalization library/profile and fixtures across processes. Compute record digest using an unambiguous canonical envelope containing schema version, project ledger identity, monotonic sequence, previous digest and body (SHA-256); append with a per-project transactional lock so concurrent appends cannot fork the chain. Never expose credential material or rely on a hash as encryption.

Bundle `manifest.json`, baseline/current run definitions, retained/redacted observations as NDJSON, feature and contract results, comparison, incident/impact paths, ledger segment with start/end anchors, algorithm/environment information, `README.md` and human-readable report. Manifest includes path, byte length, SHA-256, schema version and omissions. Verify exact manifest membership, paths are safe (no traversal/symlink extraction, bounded file size/count), file hashes, canonical record hashes, order, link continuity, and expected trusted head if independently supplied. Reject duplicate entries and unexpected payloads; treat unsigned/unanchored bundle as self-consistent only. A future signed checkpoint may establish stronger provenance; v1 does not claim legal chain of custody or authentic origin.

Offline `verify` checks integrity; `replay` re-runs supported pinned analysis using included eligible data and compares decisions/effects within documented numeric tolerances. If data has been redacted/expired or the algorithm is unsupported, label replay partially available/unavailable. Clearly distinguish **re-analysis** of captured observations from **re-execution** against a mutable network endpoint (not reproducibility guarantee). Reports list comparison limits and redaction policy. HTML export, if offered, escapes all untrusted content; Markdown report and JSON bundle are mandatory.

## 11. API, CLI and integration contract

Prefix `/api/v1`; expose OpenAPI types and a consistent error envelope `{code,message,request_id,details}` with safe metadata. List endpoints paginated and bounded; timestamps UTC; mutating endpoints validate state and authorize project. Idempotency keys for costly creates/runs. API accepts secrets only through a dedicated credential endpoint/configuration boundary; response always masks values.

| Method / resource | Purpose |
|---|---|
| GET `/health/live`, `/health/ready` | Process vs DB/migration readiness; no secret details |
| GET/POST `/projects` | Project context and authorized creation/list |
| GET/POST `/projects/{p}/endpoints` | Register/list endpoints; `/revisions` create configuration revision |
| POST `/projects/{p}/endpoints/{id}/test` | Bounded authorized connection test with cost cap |
| GET/POST `/projects/{p}/suites` | Import/list versioned suites and contracts; validation errors |
| POST `/projects/{p}/runs` | Enqueue with baseline/candidate/confirm kind and pinned settings; 202 + run ID |
| GET `/projects/{p}/runs/{id}` | Progress, attempts, safe budget and errors |
| POST `/projects/{p}/runs/{id}/cancel` | Request cancellation; idempotent |
| GET/POST `/projects/{p}/baselines` | List/create from completed runs; `/{id}/approve` and revoke commands |
| POST/GET `/projects/{p}/comparisons` | Initiate/retrieve versioned analysis and gate report |
| GET/POST `/projects/{p}/graphs` | Versioned graph creation/read |
| GET `/projects/{p}/incidents` | Filter cases and view evidence paths; acknowledgement/resolution actions |
| GET `/projects/{p}/incidents/{id}/export` | Authorized bundle (bounded size or asynchronous job) |
| GET/POST `/projects/{p}/schedules` | Enable/disable and configure windows/caps |
| GET `/projects/{p}/audit` | Authorized operational audit; bounded and redacted |

Define final exact schemas in OpenAPI and generated frontend client contracts. CLI subcommands: `demo`, `suite validate/import`, `endpoint add`, `run start/status/cancel/wait`, `baseline create/approve`, `compare`, `gate`, `incident export`, `verify`, `replay`. Standardize `--json`, timeouts and nonzero exit conventions. CI uses least-privilege scoped token in secret storage and exports the decision summary, not privileged raw prompts by default. Do not require API network access to verify a bundle.

## 12. Dashboard product design

Design an original, restrained engineering console, dark graphite/blue with readable status colors and light theme optional. Focus on signal interpretation. Avoid fake health scores, decorative counters, unexplained percentages and cloned vendor UI. Keyboard navigation, readable contrast, focus order, status labels plus color, responsive tables, empty/loading/error/permission states.

| Screen | Main evidence and actions |
|---|---|
| Overview | Endpoint states with distinct drift/operations/unknown, recent cases, sample freshness, budget status; choose project |
| Endpoint detail | Revision timeline, approved baseline and compatibility metadata, runs/schedules, connection test |
| Probe laboratory | Suite revision/editor, contract definitions, safe validation, preview cost and run plan |
| Runs | State, eligible/excluded samples, attempts, cancellation, budget and failures |
| Compare | Baseline/candidate selection, compatibility banner, distributions and rates with n/CI, adjusted significance, gate explanation |
| Investigation | Timeline, reason and affected contract table, side-by-side eligible observations, dependency paths, evidence links, acknowledge/export |
| Impact graph | Typed nodes, affected paths, unknown coverage, frozen graph revision; accessible table fallback |
| Policies and settings | Gate policies, role access, credentials masked, retention, schedule and budgets |

Landing/demo flow: start with a simulated baseline; run harmless paraphrase then regression; reveal a failed invoice/tool contract while classification remains unaffected; inspect impact and evidence; export and verify; demonstrate CI decision. Label synthetic data prominently. Poll run status with backoff rather than realtime infrastructure in v1.

## 13. Security, privacy, and threat model

Treat the project as handling secrets and untrusted model output. Production defaults deny external network calls until a permitted provider is configured. This is a design checklist, not a security certification.

| Threat | Required control/test |
|---|---|
| SSRF via user-supplied URL or redirect | Configured allowlist of hosts/schemes/ports; external HTTPS only; disable redirects, validate resolved addresses and enforce network egress policy/proxy against private, loopback, link-local and metadata targets, IPv6 and DNS rebinding. Local simulator uses isolated explicit test mode, never a wildcard bypass. Test blocked forms and redirects. |
| Credential leakage | Dedicated encrypted credential store or externally injected secret reference; encryption key outside DB, rotate/revoke process; no secrets in logs, exceptions, raw request headers, bundles, frontend or Git; redact known token/key patterns and test sentinel secrets |
| Broken access control | Server-side project membership and role checks on every resource, including runs, graph links, exports, jobs and audit; cross-project denial tests; session expiry and scoped API token hashing/revocation |
| Malicious payloads | Strict size/token/tool/schema limits; JSON validation without remote resolution; escaped UI/report content; no eval or arbitrary plugin/code execution; do not execute provider tools |
| Resource/cost abuse | Per-project/endpoint budgets, rate/concurrency limits, bounded queues, retry limits, upload/export size limits and cancellation |
| Retention and privacy | Synthetic default, explicit consent for other data, documented redaction before storage where configured, per-project retention, restricted raw viewer privilege, deletion audit/tombstones without retaining removed content; export omissions explicit |
| Evidence tampering | Transactional chain, verifier, trusted head separately stored; backup/restore and corruption tests; do not call unanchored hashes proof of authenticity |
| Browser attacks | Same-origin deployment, secure HTTP-only SameSite cookies, CSRF protection for cookie-auth writes, narrow CORS/dev origin, security headers, escaping and no dangerous raw HTML |
| Supply chain | Lock dependencies, CI security scan, review secrets/artifacts, provenance and licenses, non-root minimal images, no secrets baked into image |

Keep credential and privacy boundaries documented. Conduct threat modelling and dependency/license review before publishing; pending legal/regulatory requirements depend on actual deployments. Raw outputs are configurable, off for sensitive workflows; replay limitations must be prominent. Retention deletion may invalidate replay but should not claim unchanged bytes remain. Avoid recording actual user data in public benchmark fixtures.

## 14. Reliability, observability and deployment

### Operating model

- `api`, `worker`, `scheduler`, `postgres`, and static frontend/reverse proxy services. Compose for dev and small self-hosted install. Use production TLS and credentials, pinned images, non-root containers, limited network access, liveness/readiness and persistent volumes. No published database port in production.
- Separate environment profiles: `demo` (isolated simulator, synthetic seed), `dev` (local logs), `production` (auth, deny external by default, real secrets and persistent storage). Provider test is opt-in, not part of default test target. Startup refuses weak/missing prod auth or encryption configuration.
- Structured JSON logs include request/run/job IDs, states and safe timing; no raw payloads or secrets. Metrics: queue depth/oldest age, run duration, attempt/errors, budget reserves/usage, eligible rate, incident count, ledger append failure, freshness and DB status. App telemetry is separate from endpoint data. Avoid high-cardinality IDs in labels.
- Worker crash recovery uses leases; schedule slots unique; migrations run once as a deployment step. Backups protect database and required secret/key material separately. Test restore to separate environment, then verify evidence head and replay a known fixture. Document upgrade/rollback; schema changes need migration strategy, not blind destructive downgrade.
- Operational runbooks: provider outage/rate limit, queue backlog, stale baseline, budget exhaustion, incident review, failed verification, lost/rotated credential, failed migration, backup/restore and data deletion.

### Proposed reliability targets (acceptance targets, unmeasured)

For a development baseline of 4 CPU / 8 GB RAM (actual test hardware recorded): 10 endpoints, 3 suites/endpoint, 100 probes/suite, capped concurrency of 4 external calls; local API reads p95 under 500 ms under 10 concurrent users excluding provider and bundle generation; 1000 stored observations paginated; worker resumes after crash without duplicate stored sample IDs; no lost committed evidence; backups demonstrated with target RPO 24h and target RTO 2h on test dataset. Document test dataset size and actual metrics. Treat these as initial requirements, not claims of achieved SLOs. Profile before scaling.

## 15. Research and evaluation protocol

Keep the research contribution framed as a testable integration hypothesis: *contract-aware release forensics can improve actionable regression detection and downstream impact reconstruction compared with signals alone under controlled conditions*. Novelty must be assessed with an actual literature review; the source idea references black-box fingerprinting, token-efficient change detection, TrackLLM, and commercial/open-source observability products. These citations and any novelty claims have not been independently verified in this revision. Phase 0 must record verified sources, methods and related-work limitations before publication.

### Research questions and ablations

| RQ | Experiment and comparator |
|---|---|
| RQ1 Change detection | Exact match, deterministic contract-only, and feature-distance threshold vs feature-level corrected statistical change |
| RQ2 Actionability | Endpoint-only alert vs typed contract-aware verdict; distinguish benign and harmful drift |
| RQ3 Impact | Endpoint-level all-workflows flag vs declared graph traversal vs independently labelled impacted workflow set |
| RQ4 Cost | Fixed probe schedule baseline vs adaptive selection (post-v1) at equal call budgets; compare delay/precision/recall |

### Simulator and dataset

Build a local OpenAI-compatible subset fixture service with seeded scenario configurations and separate inaccessible detector-side ground truth. Scenarios: unchanged control, harmless variation, malformed/missing fields, structurally valid wrong values, wrong tool arguments/tool selection, changed classifier, refusal shift where measurable, latency-only, transient errors/rate limits, missing usage, mixed change, changed probe config and sparse samples. Each defines injected onset window, magnitude, affected probes/contracts and independent expected impact; provide oracle labels outside detector input. Use multiple seeds and disjoint development/calibration vs held-out evaluation seeds and scenario mixes. Test low/medium/high effects, record sample sizes and provider-independent cost proxy (calls/tokens when known). Do not let detector infer scenario IDs or use benchmark labels as features.

Before final evaluation, freeze features, thresholds, baseline comparator settings, test families, seeds, metrics, confirmation policy and exclusion rules. Report precision/recall/F1 for harmful incidents, benign drift reporting separately, false-incident rate over *no-change monitoring windows*, missed detection, detection delay with censored misses, impact precision/recall, coverage/abstention, API calls, observed/estimated token cost and runtime. Show uncertainty across independent runs/seeds and raw numerator/denominator. For delay, define onset/first confirmed alert and report misses rather than hiding them. Benchmark all comparators on identical recorded samples where appropriate; separately evaluate sequence schedules if query counts vary.

### Proposed evidence gates (calibrate before held-out test; do not invent results)

- Unit fixtures: correct verdicts for critical hard failures, no-change, incompatible settings, insufficient sample, and operational failure; all known graph-path fixtures exact; verifier rejects one-byte changes and malformed/unsafe bundles.
- Controlled held-out research target: harmful incident precision and recall >=0.85, false confirmed incidents <=0.05 per unchanged independent evaluation unit, impact precision and recall >=0.90, plus confidence intervals, coverage and honest failure cases. Specify evaluation unit and window count in protocol; if results miss targets, report failure and revise on development data, then use a fresh holdout.
- No live-provider superiority claim from simulated results. Optional live exploratory repeated probes use approved budget and no injected identity claim. Record exact run settings, observed metadata and limitations.

## 16. Definition of production-ready v1

All items must be demonstrably true; missing items are release blockers unless documented as accepted limitations that do not undermine core claims.

- Clean clone starts local demo with documented command, no external API key, and generates baseline/candidate, comparison, incident and bundle.
- Three showcase workflows and multiple change/control scenarios; clear separation of harmful, benign, operational, unknown and execution failure.
- Approved versioned baseline, compatibility checks, reproducible analysis, and valid policy/CLI exits.
- Durable runs, job recovery, idempotency and retry/cancellation/budget tests; scheduled runs are disabled until configured.
- Authorization and secret/SSRF tests pass; fixed dependency and build checks; no sensitive fixture or real credential in repo/artifacts.
- Evidence verifier rejects mutation, unsafe paths, duplication and chain discontinuity; distinguish anchors and replay limitations.
- Dashboard communicates sample counts, real data, uncertainty, impact paths and actionable states; keyboard/error/empty-state tests.
- Automated unit/integration/E2E tests, lint/types/build, migrations and container smoke succeed; actual logs/results recorded.
- Benchmarked target workload, backup/restore, deploy/rollback and operating runbooks tested/documented; no fake performance claims.
- README, threat model, ADRs, OpenAPI, config reference, suite examples, CI example, evidence format and verification docs, research protocol/results/limitations, license/third-party notices and release changelog.

## 17. Delivery plan and risk register

Indicative solo/Codex-assisted plan: 8–12+ working weeks depending on testing, review and external constraints. Phase gates matter more than dates. Do not attempt dashboard before vertical slice passes. Detailed implementation and acceptance commands live in companion file.

| Risk | Early mitigation / decision |
|---|---|
| False positives due to stochasticity/correlation | Controls, fixed comparisons, sample planning, uncertainty, confirm windows, measure false incidents |
| Invalid baseline | Explicit compatibility, approval, expiry/revocation, pinned versions and recorded metadata |
| Costs or blocked provider access | Offline-first, opt-in external smoke, caps including retries, queues, honest unknown pricing |
| Partial/failed runs misclassified | Typed observation/run statuses and policy abstention; never count transport failures as broken semantic contracts |
| Inference of hidden releases | Report observation and planned changes only; distinguish hypotheses from evidence |
| Sensitive payloads | Synthetic default, redaction, limited export permissions, TTL, no prompts in logs |
| Evidence overclaim | Hash-chain semantics, manifest, trusted checkpoint distinction, replay limits |
| Scope creep | Modular monolith, fixed demo, one connector, deferred SaaS/embedding/adaptive features |
| Weak originality | Related work audit, ablation and controlled workload; product value is investigation workflow, not novelty slogan |

## 18. Roadmap after validated v1

P1: second provider with adapter conformance suite, webhook notifications, signed externally anchored manifests, explicit equivalence tests and better sequential statistics, optional local embedding signals, richer schedules and cost/coverage views. P2: adaptive probe research and independent benchmark, OIDC/SSO and fine-grained collaboration, object storage, external queue only when workload demands, data residency, enterprise deploy. Keep new policies opt-in and backward-compatible evidence readers.

Product distribution: release a documented local framework and reproducible demo/benchmark; gather engineering feedback. Consider a Community edition and a Team/Enterprise offering only after validated usefulness. Select open-source license and commercial boundary explicitly before public release; avoid promising licensing, monetization or patentability here.

## 19. Owner decisions before release

- Choose project license and public repository policy; no license assumed or copied.
- Confirm first external provider, permitted hosts, usage budget and trial credential method. Default is simulator-only until explicit approval.
- Decide data-retention defaults (proposal: synthetic redacted payloads 30 days, derived records/metadata 90 days, explicit legal/operational retention review); clarify replay after expiry.
- Decide deployment host/TLS/access model, backup location and acceptable RPO/RTO.
- Confirm critical contract policy, baseline minimum samples, benchmark practical thresholds and CI treatment of warnings; freeze in versioned configuration.
- Validate research sources and any novelty/publication claims; no measured results exist yet.

**Final recommendation:** the first milestone is a reproducible experiment and portable investigation, not a fancy dashboard. Every subsequent component should make that evidence safer, more useful, easier to inspect and operationally reliable.
