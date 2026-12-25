# Traceability

G = phase guide under docs/spec, B = production blueprint. Numbered ranges follow
the acceptance bullets in source order. See [Phase 0](status/phase-0.md) and [Phase 1 evidence](status/phase-1.md).

| Phase and ID | Source | Verification | Status |
|---|---|---|---|
| 0 FND-01 | G0 acceptance 1, B4 | Fresh locked sync, installed version, smoke, unit command and wheel reinstall | Passed locally |
| 0 FND-02 | G0 acceptance 2, B13 | check.py, test_foundation.py safe example, rejection and socket guard, workflow review | Local checks and [hosted CI](https://github.com/KRAZATEC/FLIGHTREC/actions/runs/51766893307) passed on 09173a6 |
| 0 FND-03 | G0 acceptance 3, B8/15 | Manual protocol and related-work review against scenarios, metrics, splits and citations | Design reviewed |
| 0 FND-04 | G0 acceptance 4, B4/5/10/13/19 | Manual ADR 001–007, schemas, threat model, source and license review | Design reviewed |
| 1 RES-01 | G1.1, B4/6 | Locked installation, socket guard, offline demo and test suite | Passed locally |
| 1 RES-02 | G1.2, B6/8 | test_replay_and_oracle, repeated development output | See Phase 1 report |
| 1 RES-03 | G1.3, B7 | test_scenarios, test_transport and demo | Passed on controlled cases |
| 1 RES-04 | G1.4, B5/8 | test_controls, test_revision_and_unsupported, test_transport, test_truncation_and_critical | Passed locally |
| 1 RES-05 | G1.5, B8 | test_statistics, test_holm_properties, test_replay_and_oracle | Passed locally |
| 1 RES-06 | G1.6, B15 | test_confirmation_and_metrics, measured dev JSON, separate oracle | Measured, weak-change limitation |
| 1 RES-02/05/06 extension | G1, B8/15, ADR 009 | test_sensitivity.py, original digest replay, paired sensitivity and noisy controls | [Measured](status/phase-1-sensitivity.md) |
| 2 CTL-01 | G2.1, B4/5 | test_fresh_schema, test_upgrade_preserves_rows, Alembic check, [rollback](api/control-plane.md) | Passed locally |
| 2 CTL-02 | G2.2, B5 | test_scope_and_revisions, test_digest_input_order | Passed locally |
| 2 CTL-03 | G2.3, B11/13 | test_roles_and_tokens, test_access_after_membership_disabled, test_composite_constraint, project/parent probes | Passed locally |
| 2 CTL-04 | G2.4, B13 | test_sentinel_and_defensive_inputs, test_credentials, production guard and profile tests | Passed locally |
| 2 CTL-05 | G2.5, B6/11 | test_bad_wire_payload, test_request_boundary, remote references and schema negatives | Passed locally |
| 2 CTL-06 | G2.6, B11 | test_openapi_contract, unit regression suite, both development benchmarks | [Passed locally](status/phase-2.md) |
| 3 RUN-01 | G3.3, B6 | test_durable_execution, demo API and worker | Passed locally |
| 3 RUN-02 | G3.3, B6 | test_durable_execution, test_concurrency_and_token_ceiling | Passed locally |
| 3 RUN-03 | G3.3, B6 | test_budget_and_errors, test_mock_chat | Passed locally |
| 3 RUN-04 | G3.4, B6 | test_concurrency_and_token_ceiling, test_budget_and_errors | Passed locally |
| 3 RUN-05 | G3.1–2, B13 | test_execution.py, test_mock_chat, test_production_fails_closed | Passed with mocks |
| 3 RUN-06 | G3.5, B5 | test_budget_and_errors, test_tool_as_data | Passed locally |
| 3 RUN-07 | G3.5, B5 | test_durable_execution, test_critical_failure_blocks_snapshot | Passed locally |
| 3 RUN-08 | G3.6, B13 | [Security and PostgreSQL results](status/phase-3.md) | Passed locally, live smoke omitted |
| 4 DET-01 | G4.1, B8 | test_gate_flow, repeated comparison and retained replay | Passed locally |
| 4 DET-02 | G4.2–3, B8 | test_gate_flow and release demo | Passed locally |
| 4 DET-03 | G4.1, B8 | Report schema, kernel tests, coverage and Holm tables | Passed with omissions disclosed |
| 4 DET-04 | G4.2, B8 | Confirm ordering and held-out paired trajectory limitations | Detection target missed |
| 4 DET-05 | G4.3, B8 | Critical block vs provider failures | Passed locally |
| 4 DET-06 | G4.5, B8 | [Regression checks](status/phase-4.md) | Local |

| 5 EVD-01 | G5.1, B9 | Typed graph, mixed demo paths, test_gate_flow | Local |
| 5 EVD-02 | G5.2, B9 | Incident transition, frozen snapshots and dedup | Local |
| 5 EVD-03 | G5.3, B10 | Parallel export and canonical fixture | Local |
| 5 EVD-04 | G5.4, B10 | test_reject, test_unanchored_and_gate | Local |
| 5 EVD-05 | G5.4, B10 | Omission metadata, mock sentinel, withdrawal | Local |
| 5 EVD-06 | G5.4, B10 | Offline retained replay and unavailable after expiry | Partial replay by design |
| 5 EVD-07 | G5.5, B11 | CLI codes and drill | Local |
| 5 EVD-08 | G5.6, B11 | [Demo and export](status/phase-5.md) | Local |
| 6 UX-01 | G6.1, B12 | Real API with demo workspace | Local |
| 6 UX-02 | G6.2, B12 | Playwright baseline through export | Local |
| 6 UX-03 | G6.3, B12 | Coverage, intervals and signal tables | Local |
| 6 UX-04 | G6.4, B12 | Graph/table, escaped content and status labels | Local |
| 6 UX-05 | G6.6, B12 | [Screenshots, tests and walkthrough](status/phase-6.md) | Chromium only |
| 7 OPS-01 | G7.1, B13 | Concurrent tick, slot uniqueness and profile checks | Simulator only |
| 7 OPS-02 | G7.2, B11 | CLI gate and examples/ci/gate.yml | Local |
| 7 OPS-03 | G7.3, B13 | Compose configuration, pinned non-root image, production settings | Host validation pending |
| 7 OPS-04 | G7.4, B14 | Readiness, metrics, structured logging and sentinel | Local only |
| 7 OPS-05 | G7.5, B13 | Expiry tombstone, authorization and replay cutoff | 0005 payload removal, backup disposal pending |
| 7 OPS-06 | G7.6, B14 | Encrypted restore, head checks, removal and re-export | Local drill |
| 7 OPS-07 | G7.7, B14 | [Scan and workload report](status/phase-7.md) | Partial |
| 8 REL-01 | G8.5, B16 | Simulator demo, browser verification and replay | Local |
| 8 REL-02 | G8.2, B15 | [Fresh evaluation](research/validation-v2.md) | Expanded synthetic profile passed, original missed |
| 8 REL-03 | G8.4–5, B16 | [Checks and remaining risks](status/release-2.md) | Partial |
| 8 REL-04 | G8.3, B14 | Workload and backup restore | [Distinct probes](status/distinct-drill.json), no production SLO |
| 8 REL-05 | G8.4, B13 | [Acceptance evidence](status/production-acceptance.md), live controls pending | Blocked |
| 8 REL-06 | G8.6, B16 | Notices, inventory and working tree | Apache-2.0 selected, distribution review pending |
| 8 REL-07 | G8.6, B16 | Release checklist and recommendation | No publication authorized |

## Test strategy

Maintain prior gates on every phase. Add deterministic unit and property tests for
pure algorithms, independent expected values and adverse boundary cases. Use disposable
PostgreSQL for migrations, isolation and concurrent locking. Mock outbound transport
for adversarial tests. Never use production data or endpoints. Any live smoke requires
separate approval, allowlist and budget. Run UI tests against an isolated real backend
and synthetic simulator. Record versions, fixture sizes, failures and unavailable checks
alongside results. Reconcile guide §4 cases at each applicable gate.
