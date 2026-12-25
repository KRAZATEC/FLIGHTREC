# ADR 012 · Pinned decisions and evidence

Use the existing two-sample kernel on persisted feature rows. Do not fabricate
response text for re-extraction. A window pins sample IDs, feature and contract
revision identity, eligible denominators, missingness and failure counts.
Sort probes and keys before applying Holm so JSONB ordering cannot affect
replay. Numeric effects use candidate minus baseline medians. The fixed policy
takes strict critical failure before incomplete coverage, then harmful regression,
warnings and pass. Statistical monitoring requires a later disjoint confirmation
with matching evidence. A maximum of four monitoring looks is enforced per
baseline. Independent random streams belong to execution plans. Historical
serial-v1 controls and serial-v2 controls cannot silently mix. An explicit
release can nominate a different endpoint. A pass does not demonstrate equivalence.

A project lock serializes writes, comparison idempotency, case aggregation
and hash chain appends. The deduplication identity contains the baseline,
endpoint, graph, category and affected signals. Each revision links a scoped
endpoint and suite to typed contract, component and workflow paths. Derived
impact is a set of declared potential paths. Acknowledgement and closure append
new events. Frozen case snapshots remain associated with their graph.

The v1 envelope hashes canonical JSON and stores the event digest. The ZIP
includes a full prefix of digest envelopes and selected case data with an export
commitment. A trusted external checkpoint is needed for provenance. Numeric
replay is deliberately partial when raw data is absent. Size limits currently
require archival planning before a project reaches 10,000 entries. No signing,
external witnesses or automatic ledger compaction.
