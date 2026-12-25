# 006 · Evidence profile 1

Accepted design. Formatting-dependent JSON cannot support stable replay. Use a pinned
[RFC 8785](https://www.rfc-editor.org/rfc/rfc8785) implementation with cross-process
fixtures before enabling writes. UTF-8 without BOM, UTF-16 key ordering, no extra
whitespace or Unicode normalization. Reject duplicate keys, invalid Unicode, nonfinite
numbers and integers outside ±(2^53−1). Use finite binary64 for measurements, scaled
integers for exact amounts and fixed UTC strings per schema. Hash original file bytes
separately from canonical records.

SHA-256 over the entire canonical object {schema_version, project_id, ledger_id,
sequence, previous_hash, body}. Sequence starts at 1 with null predecessor, then
lowercase hex. Body includes record type, IDs, actor, UTC time and permitted facts.
Lock project head and append/update in one transaction. Record profile transitions as
new linked segments and retain prior readers. Keep credentials and expirable payloads out.

Manifest lists exact members excluding itself, byte lengths, hashes, versions and
omissions. Bound compressed and expanded sizes and count. Reject unsafe, duplicate,
symlink and unexpected paths. Verify without extraction, recompute sequence and links,
check body references against payload digests and compare independently supplied head.
Without an external anchor, a rewrite can be internally consistent. No origin guarantee.
Replay uses retained observations only. Signed checkpoints would require trust and key
distribution beyond this release.
