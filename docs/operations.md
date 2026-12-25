# Local operation and deployment boundaries

## Persistent simulator

Prerequisites and the one-command disposable drill are in [README](../README.md).
To keep synthetic projects between restarts, use a dedicated demo volume.
From the repository root in PowerShell 7 use a private, unrecorded terminal.
Generate the password only on first use and retain it in your secret manager.
Use the same URL-safe password on subsequent starts.

```powershell
$env:FLIGHTREC_DEV_PASSWORD = backend/.venv/Scripts/python -Ic "import secrets;print(secrets.token_urlsafe(32))"
docker compose -f infra/compose.demo.yaml up -d --build api worker
docker compose -f infra/compose.demo.yaml exec api .venv/bin/python -Im flightrec.db bootstrap
```

Bootstrap prints a one-time token on a TTY. Save privately. Use rotate in place
of bootstrap to replace operator access. Revoke independent grants separately.
Start the dashboard from frontend with FR_PORT set to 8181 and npm run dev.
Use the [CLI demo](api/investigations.md) with --port 8181 for preloaded records.
Use the same Compose file and --profile schedule up -d scheduler to enable
simulator schedules. Use stop for shutdown. Never use down -v on retained data.
For host mode use the [loopback setup](api/control-plane.md) and launch
`python -Im flightrec.operations` from backend with the same environment as
the API. Use --once to materialize current slots and exit.

The scheduler uses UTC intervals from schedule creation and handles the
current interval only. Earlier missed intervals are skipped. It creates a
unique slot and job transactionally or records overlap. Disabled, expired,
superseded or unauthorized schedules cannot initiate new calls. The worker
rechecks the slot deadline. Queueing is separate from manual comparison and
confirmation. Collected observations never promote themselves. No external
provider scheduling or catch-up bursts.

## Production configuration review

Production is blocked pending owner decisions and host validation. The template
infra/compose.production.yaml targets Linux Compose, a dedicated private
external network named flightrec-private and separately administered, persistent
TLS PostgreSQL. Verify the network is internal, has no public database port,
allows only the API, worker, scheduler and database, and blocks internet and
metadata access at host level. A named external network alone cannot enforce
this. Publish only the reverse proxy over TLS. The API binds host loopback
8181. Serve frontend/dist from the same origin. Validate Host and exact
Origin before forwarding writes. Strip Origin only after that validation,
drop client-supplied forwarded headers and disallow cross-origin reads. Disable
request body and authorization logging. Set HSTS after TLS validation, frame
denial, nosniff and a restrictive self-only CSP. Never expose Vite or demo mode.
Preserve same-origin requests under /api/v1 and restrict health probes.

Supply DATABASE_CA as a local CA file and FLIGHTREC_DATABASE_URL via protected
runtime configuration, with a dedicated non-postgres role, strong password,
DNS hostname, sslmode=verify-full and its own database. Protect Docker inspection
permissions. Use a separate migration identity. Run the maintenance profile
migrate job once after backup and before starting writers. Use the runtime API
service with the command flightrec.db bootstrap on a private interactive terminal
before production readiness. Check /health/live, /health/ready, head 0005 and
Alembic drift. Run workers only after readiness. Roll back code only if database
compatible. Restore to a clean isolated database for an incompatible schema.
Do not use downgrades to reset history.

## Response and retention

- Follow authenticated project metrics for queue states, leases, token reserves,
  unknown usage, eligible samples, baselines and open cases. Correlate with
  structured worker termination logs and audit. Investigate rising queue depth,
  repeated authorization failures, expired leases or loss of readiness.
- If a worker stops, restart with the same profile. Wait for lease expiry.
  Inspect unconfirmed attempts and budget before authorizing more work. An
  interrupted call may have been billed. Never retry credentials blindly.
- Disable a failing schedule, cancel active work and verify current grants.
  Rotate local access immediately after exposure. For an approved endpoint
  change, register a revision and compare as release. Replace stale baselines
  only after review. A ledger mismatch requires quarantining the archive and
  comparing the head through a separate trusted channel.
- The installed profiles never persist raw replies, proposed tool arguments
  or labels. An administrator may DELETE /runs/{id}/samples on terminal runs
  under a project. The same access cutoff applies automatically after 30 days. A manual tombstone blocks sample retrieval and excludes
  sample data and replay from subsequent exports. Migration 0005 additionally
  clears sample, contract and feature payloads and the withdrawn side's replay
  arrays. It keeps observation identities, statuses, counters, verdicts,
  immutable revisions, decisions and audit records. Do not store sensitive
  inputs. PostgreSQL old tuples and WAL may remain until maintenance.
  Withdrawn material may survive in earlier exports and backups. Reapply
  withdrawals before restoring access. Agree legal retention and disposal
  windows before any real deployment.

## Backup and restore

infra/drill.py performs a non-destructive synthetic pg_dump custom-format backup,
restores into restore_demo and checks the project ledger head and offline replay.
It excludes the API token table and never targets a configured database.
For a live installation use separately secured DBA tooling with credentials
from a protected service file. Stop writes, record heads out of band, take
a consistent pg_dump -Fc into encrypted controlled storage, back up CA and keys
separately and rotate backups on the approved schedule. Restore with pg_restore
--exit-on-error --no-owner to an empty isolated database, confirm schema and
heads, rerun verification and review revocations and withdrawals before cutover.
Test recovery regularly. Daily backups and a two-hour recovery budget are
targets only. A local timed restore does not establish a production RPO/RTO.

## Operating policy for the synthetic installation

Use a daily UTC maintenance window. Under each project, an administrator
should POST an empty object to /api/v1/projects/{id}/retention/sweep until
processed reaches zero. Each request covers at most ten terminal jobs.
Alert on backlog or errors. Run the same sweep after upgrading old
withdrawals and before reopening restored databases. DELETE a terminal
run's samples to withdraw immediately. Never restore or retain sensitive
data in this installation. These are operational defaults pending host
validation and applicable data-owner requirements.

Keep one encrypted off-host backup daily for seven days, then expire the
snapshot and key material under the operator's approved disposal procedure.
Keep keys outside the backup set. Record independently held withdrawal
IDs and ledger checkpoints. Before a restore opens for use, reapply
withdrawals since the backup and verify the restored checkpoint. Hold
access closed on mismatch. Remove operator and project grants on restore,
provision fresh grants through a private console, and run a timed isolated
recovery exercise monthly. Target 24 h RPO and 2 h RTO. No persistent
backup job, key vault or deletion of third-party copies is provisioned by
the application.

Use the repository owner's private contact channel for security reports.
Do not send secrets or public issue reports. Maintain an acknowledged
private escalation path and coverage before connecting real data.

## Independent checkpoints

Immediately after export, have a second operator use a separately issued
viewer token over the trusted loopback client. Quiesce other ledger writes
for this short interval. From backend with FR_API_TOKEN set privately run

~~~powershell
.venv/Scripts/python -Im flightrec.cli checkpoint $project .venv/head.json
Remove-Item Env:FR_API_TOKEN
.venv/Scripts/python -Im flightrec.cli replay $bundle --checkpoint .venv/head.json
~~~

Use a fresh file. Store the checkpoint separately under reviewer control.
The verifier checks project, exact sequence and hash. A later head will
fail verification of a shorter prefix. A co-located copy in a demonstration
proves the mechanics only. The database administrator can rewrite history
before capture. This design assumes trusted custody and provides no signature.

## Isolated profile check

Build the check image from the README and run ./infra/assurance.ps1 using
PowerShell 7.4+. The disposable fixture uses an internal-only Docker network,
no published ports, tmpfs database and ephemeral TLS keys. An owner runs
migrations and a restricted login exercises readiness, protected API writes
and rotation. The fixture verifies rejection of a wrong server name, absence
of an IPv4 default route and rejection of direct browser writes in production.
Keep production DNS, IPv6, host firewall, reverse proxy and operator access
on a separate host acceptance checklist.

## Proxy and credential configuration

The [Nginx configuration](../infra/nginx.conf) is the tested fixture template.
In a host-controlled copy, replace the reserved flightrec.invalid server name,
exact Host with port, origin regex with escaped hostname and listener with
the chosen canonical origin. For standard HTTPS use 443 and omit :8443 in
Host and Origin. Review HSTS before enabling. Mount the host certificate chain
and key read-only at /tls/cert and /tls/key and serve the built frontend from
/srv/flightrec. Validate with nginx -t before activation. The upstream must
remain reachable only over host loopback. Retest after substitution. Permit
HTTPS from authorized clients only. Deny public API and database ingress and
deny arbitrary egress on IPv4 and IPv6. Require the host administrator to
verify effective policy, DNS, certificate renewal and restricted management
access. No host firewall rule is changed by these files.

Set MIGRATION_DATABASE_URL for the Compose maintenance profile to the
separate migration identity. FLIGHTREC_DATABASE_URL belongs to runtime
services. Both must use sslmode=verify-full. Never pass either URL as a
command argument or log resolved Compose settings. Use the runtime API
service with an overridden command for private operator provisioning.
Do not grant the runtime identity schema ownership. Do not leave migration
credentials in a long-lived process environment.

## Encrypted backup and quarantine restore

Run on trusted Linux backup and recovery hosts with Bash, PostgreSQL 17
client tools, OpenSSL 3, coreutils and protected libpq service and password
files. Use a service with explicit dbname, host, user, sslmode=verify-full
and sslrootcert. Keep the passfile owner-only. Set PGSERVICEFILE, PGPASSFILE
and PGSERVICE privately. Never put passwords in scripts or the repository.

1. Stop writers and verify independently captured project checkpoints.
   The archive script checks ledger stability. That check alone cannot
   detect changes outside the ledger. Use the custodian's verified RSA
   recipient certificate. Keep the decryption key off the backup host.
2. Use two separately provisioned private directories with hard-link support.
   Run the following from the root with paths supplied by the operator.

~~~bash
bash infra/archive.sh "$RECIPIENT_CERT" "$ENCRYPTED_STORE" "$CHECKPOINT_INBOX"
~~~

3. The command prints a unique basename after both files are published.
   The .cms file is a streamed encrypted custom dump. The .heads file holds
   its SHA-256 and project sequence and digest rows. A partial pair is unusable.
   Have the reviewer independently compare each recorded head, retain the
   manifest under separate access control, and confirm durable offsite copy
   and retention. The digest requires a trusted manifest. The scripts never
   create external accounts or automatically upload, rotate or prune backups.
4. Restore only a trusted archive on a separate isolated recovery host.
   Stage immutable read-only copies of the pair and select an empty database
   named flightrec_recovery_* via a single fixed-host recovery service.
   Use private memory-backed /dev/shm sized for the entire decrypted dump.
   Disable swap or use encrypted swap. Supply the matching key via protected
   storage. An administrator must control the restore identity and destination.

~~~bash
bash infra/restore.sh "$CIPHER" "$REVIEWED_HEADS" "$RECIPIENT_CERT" "$RECOVERY_KEY"
~~~

5. A failure leaves the target quarantined. Post-restore checks can fail
   after transaction commit. Never cut over automatically. Validate schema,
   ownership and grants, verify the restored ledger and exports, reapply
   post-backup withdrawals from the independent register, sweep expired data
   and provision fresh grants. For an existing operator use rotate. Require
   reviewer approval before restoring access. Record backup age and elapsed
   recovery including reauthorization and validation. The fixture uses
   temporary local directories for both destinations and disposable keys.
