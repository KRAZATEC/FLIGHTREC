# Local execution and review

Use the [control plane setup](control-plane.md) through migration head 0005 and
operator bootstrap. Use synthetic fixtures only. In a separate backend terminal
with the same database URL and profile as Uvicorn, start the worker.

```powershell
.venv/Scripts/python -Im flightrec.runner
```

Use Ctrl+C to stop. The optional --once switch takes one ready job and processes
it until completion or a scheduled retry. A worker with the same profile can
resume after a lease expires. For the API and CLI walkthrough use PowerShell 7
from backend. Use an empty demo project or new names for each walkthrough.
The CLI connects only to 127.0.0.1, default port 8000, adjustable with --port. Verify this is your own Uvicorn
instance before supplying the bearer. Keep it out of shell history and arguments.

```powershell
$secret = Read-Host 'Local operator token' -AsSecureString
$env:FR_API_TOKEN = [System.Net.NetworkCredential]::new('', $secret).Password
$headers = @{ Authorization = 'Bearer ' + $env:FR_API_TOKEN }
function Invoke-FlightrecPost($url, $data) {
    Invoke-RestMethod $url -Method Post -Headers $headers -ContentType application/json -Body ($data | ConvertTo-Json -Depth 40 -Compress)
}
$base = 'http://127.0.0.1:8000/api/v1/projects'
$project = (Invoke-FlightrecPost $base @{name='synthetic'}).id
$p = "$base/$project"
$endpoint = Invoke-FlightrecPost "$p/endpoints" @{name='demo';definition=@{model='synthetic';max_tokens=512}}
$definition = .venv/Scripts/python -Ic "import json,yaml,pathlib; print(json.dumps(yaml.safe_load(pathlib.Path('../examples/suites/dev.yaml').read_bytes())))" | ConvertFrom-Json
$suite = Invoke-FlightrecPost "$p/suites" @{name='demo';definition=$definition}
Invoke-RestMethod "$p/suites/$($suite.resource_id)/revisions/$($suite.id)/estimate" -Headers $headers
$request = @{endpoint_revision_id=$endpoint.id;suite_revision_id=$suite.id;kind='baseline';idempotency_key='phase-3-baseline';call_cap=200;token_cap=250000}
$request | ConvertTo-Json | Set-Content -Encoding utf8NoBOM .venv/start.json
$run = (.venv/Scripts/python -Im flightrec.cli run start $project .venv/start.json | ConvertFrom-Json).id
.venv/Scripts/python -Im flightrec.cli run status $project $run
.venv/Scripts/python -Im flightrec.cli run wait $project $run --timeout 600
Invoke-RestMethod "$p/runs/$run/samples?limit=25" -Headers $headers
$draft = Invoke-FlightrecPost "$p/baselines" @{run_id=$run}
$draft
```

Review the run, per-probe coverage, failed contract indexes and snapshot before
choosing whether to approve. An administrator can explicitly promote a draft.

```powershell
Invoke-FlightrecPost "$p/baselines/$($draft.id)/approve" @{}
Remove-Item Env:FR_API_TOKEN
Remove-Variable secret,headers
```

For a candidate, repeat start with kind candidate and a fresh key. To cancel a
pending run use `python -Im flightrec.cli run cancel PROJECT_UUID RUN_UUID`.
Output is JSON. Wait exits 0 on completed, 4 on any other terminal execution
state or request failure or timeout. A timeout leaves the job intact.

## Authenticated API

All paths below are under /api/v1/projects/{project_id}. See [OpenAPI](openapi.json).
Use JSON {} for commands without parameters. Editors and admins may enqueue and
cancel. Project viewers may read safe metadata. Only admins manage snapshots.

| Operation | Behavior |
|---|---|
| GET /suites/{item}/revisions/{revision_id}/estimate | Initial slots, conservative per-attempt estimate, initial tokens and maximum attempts before caps |
| POST /runs | 202 with status. Same project, key and normalized body returns existing run. Changed request conflicts with 409 |
| GET /runs/{id} | Pinned plan ID, state, timestamps, attempts, counters and caps. Poll for wait |
| POST /runs/{id}/cancel | Stop future reservations. Terminal states stay terminal |
| GET /runs/{id}/samples | Paginated safe metadata. Contract indexes are zero-based in revision order |
| GET or POST /baselines | List or create draft from run_id and optional days from run creation, 1 through 30 |
| GET /baselines/{id} | Snapshot identity, approval state, expiry, digest and eligible count |
| POST /baselines/{id}/approve or /revoke | Promote one draft or revoke draft or active approval. No automatic fallback |
| GET /baselines/{id}/compatibility/{candidate} | Configuration classification, incompatible reasons and changed field names. No statistical decision |

Missing scope gives 404, insufficient role or missing chat binding gives 403,
invalid parameters or insufficient initial budget give 422. Conflicts, including
ineligible evidence or the 32 active run limit per project, give 409.

## Adapter capabilities and limits

| Adapter | Inputs and outputs | Unknown or unsupported |
|---|---|---|
| simulator-v1 | Local only. Temperature zero, synthetic label, seed 0–999, percent 0–100, scenario and bounded per-probe output. Simulates schema and tool outputs | No credential. Composite changed and sparse research scenarios excluded. Usage can be absent |
| chat-v1 | Injected OpenAI-compatible chat completions client. One user message, explicit model, temperature, max_tokens and optional route tool declaration. One choice and at most one tool proposal | No seed, simulator overrides, forced JSON mode or tool execution. Usage, region, top_p and cost can be unknown |

Both installed entry points are simulator-only. No user URL, egress override,
provider credential loader or live trial is configured. Tests bind a mock by
revision, credential ID and generation. Production configuration continues to
reject external flags. Review provider identity, approved destination, DNS time
limits, network boundary, synthetic content, credential store, token accounting,
price source and budget before any separate live trial.

See [ADR 011](../adrs/011-execution.md) for crash recovery, estimates and review.
