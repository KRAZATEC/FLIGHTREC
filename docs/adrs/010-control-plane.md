# 010 · PostgreSQL control plane and scoped bearer access

Accepted for Phase 2. [ADR 001](001-processes.md) establishes the database boundary.
Use synchronous FastAPI endpoints, SQLAlchemy Core and a short transaction per
request. Dependencies commit before sending success. The repository scopes every
resource read to its project and revision reads additionally to the logical parent.
Authorization locks the membership and project during mutations. This serializes
concurrent configuration writes within a project. Review lock granularity before
higher-volume ingestion. Composite foreign keys prevent cross-project associations
even when an ID is valid. Direct database access is a trusted administrative boundary.
No row-level security or protection against a database owner is claimed.

## Access and lifecycle

Use one locally generated installation operator and generated scoped API principals.
This simplifies the initial control plane. No user passwords, login forms, ambient
cookie credentials, browser sessions or default administrator token. Every profile
requires authentication. A fresh random 32-byte secret is shown once. Only the
SHA-256 digest over profile and token, issuance metadata, expiry and revocation
state persist. The operator receives a 30-day credential, rotatable through the
local command. Each grant creates a distinct principal and membership in exactly
one project. The membership is the role authority. Revoke and reissue to change
scope. Disablement and expiry take effect on subsequent requests.

The operator can create projects and automatically joins each as admin. It still
requires membership for object access. Scoped admins can manage their project,
issue viewer/editor grants and revoke project tokens. Only the operator can issue
an admin grant. New grants expire no later than the issuer's current token.
Rotating or revoking an issuer does not recursively revoke independently issued
grants. Review and revoke downstream grants explicitly on compromise. Archival
denies project access and preserves prior records. It does not erase data.

Same-origin deployment remains the longer term design. This CLI-oriented increment
rejects writes with Origin and never authenticates via cookies. No permissive CORS
or access token in URLs. Browser access requires a separate reviewed design before
enabling it. A future cookie path requires secure HttpOnly SameSite cookies,
CSRF validation on writes and session lifecycle tests before introduction.

## Credentials and limits

[ADR 004](004-egress.md) selects external references. Each server-generated reference
has a project, UUID, active generation and optional revocation time. The external
binding key is the tuple of project, UUID and generation. No secret resolver, secret
value, arbitrary destination, credential upload, network adapter or run route exists.
Rotation advances the binding generation, revocation is terminal. Neither operation
contacts a vault or invalidates a remote provider key. Later workers must check
this state immediately before use. Keep secrets out of arbitrary text. Pattern
rejection covers selected common formats and cannot identify every possible secret.

## Schema evolution

0001 creates control resources and immutable revision/audit triggers. 0002 adds
execution, observation and analysis storage only. Freeze db/v1.py and db/v2.py as
migration dependencies. Use a new explicit Alembic migration for future changes,
update head readiness and test previous-version data preservation. Production role
separation, deployment, restore drills and retention enforcement remain later gates.
