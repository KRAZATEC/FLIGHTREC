# 007 · Deployment and ownership

Single self-hosted installation accepted as design target. Prefer Compose over managed
SaaS to keep data local and operational scope bounded. Separate isolated demo/dev from
production. Require TLS, same-origin proxy, non-root pinned images, private persistent
PostgreSQL, restricted egress, readiness and tested restore. Scaling beyond one site
requires new tenancy, key custody and migration review. Separate check and runtime images are available.

Pending owner decisions before release

- The owner selected [Apache-2.0](../../LICENSE) for project code. Review
  dependencies, notices and public disclosure arrangements before distribution.
  Publication and deployment remain separately authorized actions.
- First provider, allowed origins, credential method, limits and spend. Default none.
- Data consent, retention, backup expiry, export access and legal review.
- Host, TLS, operator access, backup location, recovery targets and hardware confirmation.
- Approve critical rules, sample size, baseline age, effects, warning treatment, holdout
  freeze and publication claims. Provisional protocol values have no production authority.
