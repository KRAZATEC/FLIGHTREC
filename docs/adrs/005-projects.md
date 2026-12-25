# 005 · Project authorization

Accepted design. Even a single installation may contain unrelated projects. Reject
global resource lookup by caller ID alone. Require authenticated membership, scoped
queries and composite project foreign keys, including async jobs and graph edges.
Viewer reads summaries. Editor may manage suites and capped runs. Admin manages
membership, credentials, approvals, exports and schedules. Require explicit privilege
for raw access. Deny unspecified actions. Audit changes and recheck rights at execution.

Use vetted password hashing, expiring revocable hashed tokens with minimal scopes,
same-origin secure HttpOnly SameSite sessions and CSRF validation on writes. Reject
demo authentication in production. Role additions require migration with deny defaults
and a complete cross-project authorization matrix. Extra joins buy isolation.
