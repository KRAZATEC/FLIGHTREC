# Production acceptance · local review 3

**Hold production release.** The following evidence is from this workstation
and temporary Docker services. See the [previous review](release-2.md) for
research, browser and performance results and the [runbook](../operations.md)
for the operator procedure. This review did not change the research kernel.

## Commands and observed results

| Check | Result |
|---|---|
| uv sync --locked --offline and uv lock --check --offline | 51 packages, no dependency changes |
| Python check.py | Ruff and strict mypy passed on 67 files, 156 offline tests passed in 19.44 s |
| uv build --offline --no-build-isolation | Wheel and source distribution built |
| Python integration.py | 29 passed in 92.91 s on disposable PostgreSQL 17.12, including new expiry boundary test |
| Compose config with synthetic settings | Migration URL separated from API, worker and scheduler |
| ./infra/assurance.ps1 | Passed with the local check image and current mounted fixture, internal Docker network and no published port |
| Nginx | Configuration validation, TLS client, HSTS, protected route, invalid origins and authorized same-origin writes passed |
| PostgreSQL | TLS verify-full, incorrect hostname rejection, non-owner login and operator token rotation passed |
| Encrypted recovery | One synthetic observation. 1 s archive and 2 s restore at whole-second resolution. Truncated archive rejected, existing target refused, zero restored tokens, ledger heads matched and withdrawal preserved |

The new PostgreSQL test advances only the application clock. The sample
remained readable one microsecond before 30 days and returned 404 at the
deadline. Sweeps processed one run then zero. The stored payload was empty.
The isolated test also checked no IPv4 default route. No claim about real
firewall policy, public DNS or production recovery time follows.

Docker Desktop was initially stopped. After startup the isolated check
passed. Initial lint findings in the new fixture were corrected. The local
test runtime interrupted output collection during the first check, so the
full offline checks and builds were repeated. No benchmark rerun or live
data was needed. Nginx is digest-pinned. The new scripts use system OpenSSL
and PostgreSQL tools. No Python or frontend dependencies changed.

## Hosted verification after local review

The first push to private main passed [both jobs on 09173a6](https://github.com/KRAZATEC/FLIGHTREC/actions/runs/51766893307).
GitHub Actions recorded 156 offline tests in 7.77 seconds and 29 PostgreSQL
tests in 16.67 seconds. The isolated profile, dashboard, runtime image and
vulnerability checks also passed. For later revisions, match the full
candidate SHA to the [workflow run](https://github.com/KRAZATEC/FLIGHTREC/actions/workflows/ci.yml)
before recording approval.

## External evidence still required

| Gate | Evidence required for approval | Current constraint |
|---|---|---|
| Live ingress and credentials | Admin attestation of actual domain, verified TLS and renewal, firewall rules, egress and credential rotation | No target host or access method designated |
| Independent custody | Reviewer-controlled ledger heads, receipt for durable encrypted offsite archive, separate key owner | Local temporary storage only |
| Recovery and retention | Witnessed restore from offsite storage, post-backup withdrawals reapplied, timed RPO/RTO and deletion records including WAL and old exports | Only the synthetic drill was authorized |
| Hosted CI and review | Protected branch, successful offline and frontend jobs on the exact commit, independent approving review and release decision | Hosted checks available. Branch protection and independent approval still need evidence |

Before approval record the candidate SHA, workflow URL, reviewer identity,
dated change ticket, checkpoint location, restore evidence and residual
risks in the private review system. Do not include credentials. Require a
new review after any change to the candidate. A local self-review cannot
satisfy the independent review requirement. No production settings changed
and no reviewer was contacted.
