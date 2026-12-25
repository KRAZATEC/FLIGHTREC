# Security policy

Local synthetic research and authenticated control-plane testing only. No production deployment or live provider access.
Report suspected issues privately to the repository owner with affected revision,
impact and minimal synthetic reproduction. A public disclosure contact is pending.
Exclude credentials, real prompts, private exports and sensitive logs. Revoke exposed
credentials at their source immediately and notify the operator.

Keep database URLs and bearer tokens in private runtime settings. Use a private terminal
for operator provisioning. For suspected exposure, revoke scoped grants individually,
rotate the local operator and invalidate any external keys at their source. The API
only manages references. See [access lifecycle](docs/adrs/010-control-plane.md).

Treat authorization bypass, unintended spend, secret disclosure and evidence corruption
as release blockers. Reproduce offline, contain exposure, add regression coverage and
review the fix before release. See the [threat model](docs/security/threat-model.md).
