# Local control plane

Use only synthetic fixtures. From backend after [locked setup](../../README.md),
with Docker Desktop running Linux containers, start an isolated development service.
The following PowerShell commands generate a new password for **first use**.
Keep it in a local secret manager for this named volume. Restore the same value on
subsequent starts. PostgreSQL initialization does not reset an existing password.

```powershell
$env:FLIGHTREC_DEV_PASSWORD = .venv/Scripts/python -Ic "import secrets; print(secrets.token_urlsafe(32))"
$env:FLIGHTREC_PROFILE = "dev"
$env:FLIGHTREC_DATABASE_URL = "postgresql+psycopg://flightrec:$($env:FLIGHTREC_DEV_PASSWORD)@127.0.0.1:55432/flightrec_dev"
docker compose -f ../compose.yaml up -d --wait postgres
.venv/Scripts/python -Im alembic upgrade head
.venv/Scripts/python -Im alembic current
.venv/Scripts/python -Im alembic check
.venv/Scripts/python -Im flightrec.db bootstrap
.venv/Scripts/python -Im uvicorn flightrec.api:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
```

On POSIX use .venv/bin/python, export the same environment variables, and use
shell command substitution for the password. Use a private interactive terminal
without recording or transcript for bootstrap. It refuses redirected output.
Save the one-time token privately. If lost or expired use the same local command
with rotate in place of bootstrap. This replaces the current operator token.
Never pass tokens as shell arguments or in URLs. Do not expose the local HTTP service.
Stop Uvicorn with Ctrl+C and use `docker compose -f ../compose.yaml stop postgres`.
Use a separate shell without control-plane settings for offline research checks.

## Manual verification

From a second PowerShell 7 terminal on the same machine, provide the operator
token at the masked prompt. The header is held in memory for this shell.

```powershell
$base = 'http://127.0.0.1:8000'
Invoke-RestMethod "$base/health/ready"
$secret = Read-Host 'Operator token' -AsSecureString
$headers = @{ Authorization = 'Bearer ' + [System.Net.NetworkCredential]::new('', $secret).Password }
$project = Invoke-RestMethod "$base/api/v1/projects" -Method Post -Headers $headers -ContentType application/json -Body '{"name":"synthetic"}'
$path = "$base/api/v1/projects/$($project.id)"
$revision = Invoke-RestMethod "$path/endpoints" -Method Post -Headers $headers -ContentType application/json -Body '{"name":"demo","definition":{"model":"fixture"}}'
Invoke-RestMethod "$path/endpoints/$($revision.resource_id)/revisions" -Headers $headers
Remove-Variable headers,secret
```

## Contract and permissions

The [OpenAPI snapshot](openapi.json) is generated offline with
`.venv/Scripts/python -Im flightrec.api > ../docs/api/openapi.json` from backend
using PowerShell 7 or POSIX. The API serves the same schema at /api/v1/openapi.json.
GET /health/live checks process availability. GET /health/ready checks PostgreSQL,
migration head 0005 and an active operator token for the profile. These three routes
are public. Every business operation uses Authorization with a Bearer token.

| Under /api/v1 | Permission and behavior |
|---|---|
| GET /auth/me | Authenticated principal, project scope and expiry |
| GET, POST /projects | List memberships, operator-only creation |
| GET, PATCH, DELETE /projects/{project_id} | Members read, admins rename or archive |
| GET, POST /projects/{project_id}/tokens | Admin metadata list and scoped grant. Request role and optional ttl_seconds, 60–2592000, default 3600 |
| DELETE /projects/{project_id}/tokens/{token_id} | Admin revocation, disables grant membership |
| GET, POST /projects/{project_id}/credentials | Admin list or allocate an opaque reference with empty JSON object |
| POST .../credentials/{item}/rotate, DELETE .../credentials/{item} | Admin advance generation with empty object or terminal revoke |
| GET, POST .../endpoints and .../suites | Members list. Admin registers endpoints. Editor or admin imports suites |
| GET .../{item} | Member reads logical resource |
| GET, POST .../{item}/revisions | Member lists snapshots. Same write role as creation appends immutable definitions |
| GET .../{item}/revisions/{revision_id} | Scoped summary with digest, actor, UTC time, revision and resource IDs |

Creation requires name and definition. Revision POST takes only the new definition.
Endpoint definitions accept a model label, bounded temperature and max_tokens,
and an optional active credential_id. Simulator execution requires zero temperature
and no credential. See [execution and approval](execution.md) for adapter limits. No external URL is accepted. For suites convert
the [synthetic YAML](../../examples/suites/dev.yaml) to the equivalent JSON object in
definition. The same restricted offline schema validator runs on every import.
The API accepts UTF-8 JSON up to 65,536 bytes. No compressed bodies. Omit unknown
keys. Pagination defaults to limit 25 and offset 0, bounded at 100 and 100000.
Responses intentionally omit prompts, raw contracts, reference bindings and token
digests. Only token creation returns its bearer once. Disable logging of its body.

Digests cover normalized versioned content encoded as sorted compact UTF-8 JSON
with finite numbers. A suite includes the ordered probe and contract content.
They identify controlled settings independently of generated IDs and timestamps.
The same digest within a parent conflicts with HTTP 409. To reuse a configuration
select the earlier revision. Definitions are never edited in place. This is separate
from future evidence ledger canonicalization.

Errors contain code, safe message, request_id matching X-Request-ID and empty
details. Missing/invalid authentication returns 401, insufficient privileges 403,
missing or foreign resources 404, conflicts 409, oversized payloads 413, unsupported
media 415, invalid input 422 and database unavailability 503. Invalid or duplicate
query parameters return 400. Responses use no-store.

## Operations and test isolation

The dev database is bound to loopback only. The demo profile requires a separate
flightrec_demo database and its own bootstrap. Production startup rejects weak
configuration, unsupported settings, local database names, missing migration head
and absent operator authentication. It requires a dedicated psycopg URL with
sslmode=verify-full, a non-postgres role and at least 24 password characters.
Use separately provisioned TLS, database permissions and secret storage before
production consideration. No production deployment has been validated.

Back up before upgrading. Run Alembic once with no concurrent writers. Check current,
check schema drift and check readiness. A failed transactional migration should leave
the prior head. Inspect before retrying. Roll back the application only when schema
compatible. For incompatible failures restore a verified backup to an isolated database,
verify head and retained rows and switch only after review. Automatic destructive
downgrade and reset are deliberately unavailable.

Run `.venv/Scripts/python integration.py` from backend for real PostgreSQL testing.
The runner ignores application connection settings and uses a unique Compose project,
tmpfs database, random password and ephemeral loopback port. Pytest disables its
cache and permits loopback in this suite. The offline check separately disables
sockets. The container variant `python3 backend/integration.py --container` runs
from root after building flightrec-check. It shares only the disposable PostgreSQL
container's network namespace for loopback access. Docker may need registry access
to populate its image cache. The runner removes its own container and network in a
finally block. If interrupted externally, inspect the unique test project before
cleanup. Never point integration tests at persistent data.
