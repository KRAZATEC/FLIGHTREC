# Investigation guide

## Local dashboard

From backend, start the [API and database](control-plane.md) and
[worker](execution.md). In frontend run `npm run dev` and open
http://127.0.0.1:5173. Use a private terminal for the one-time operator
token. Enter it in the dashboard, which keeps it in memory until sign-out or
reload. Do not enter a provider key. The project selector includes New project.
Dev and demo data remain separate. Never expose Vite on a public interface.

1. In Endpoints register a simulator. In Probe lab import a JSON equivalent
   of examples/suites/dev.yaml. From backend, the following creates it locally.

   ```powershell
   .venv/Scripts/python -Ic "import json,yaml,pathlib;print(json.dumps(yaml.safe_load(pathlib.Path('../examples/suites/dev.yaml').read_bytes())))" > .venv/suite.json
   ```

2. In Settings map the chosen suite to the endpoint. This creates an immutable
   graph with one workflow per probe. API clients may supply explicit paths.
3. In Runs preview the total and queue baseline with unchanged scenario.
   Wait for completion. Review sample failure indexes by selecting the run ID.
   In Baselines create a draft and approve after reviewing the snapshot.
4. Queue release runs with unchanged, paraphrase and mixed in turn.
   In Comparisons choose the approved baseline, run and graph. The expected
   outcomes are pass, warn and block. A changed endpoint needs release kind.
   An incompatible control, sparse window or execution gap is inconclusive
   unless an explicit independent critical failure blocks it.
5. For monitoring use candidate, then a fresh confirm with the discovery ID.
   The same harmful signal and direction must recur. The latest comparison
   must be the discovery. Use at most four looks per baseline. Holm adjustment
   is per window. No global repeated-testing guarantee is made.
6. Incidents displays declared potential impact, unknown contracts, timeline,
   the two windows and test results. These paths describe possible downstream
   effects. They cannot establish an outage. Acknowledge, resolve or dismiss
   with a short synthetic reason. Export for independent verification.
7. Schedules enroll an approved baseline for simulator collection while the
   scheduler is running. Settings displays the fixed policy and admin audit.
   The overview and run list are recent pages, with project-wide counters.

## Command line

From backend with a running API and worker, supply FR_API_TOKEN via a masked
prompt for authenticated operations. Specify --port 8181 for the demo Compose
profile. Use a fresh output filename. CLI output is JSON.

```powershell
$secret = Read-Host 'Local operator token' -AsSecureString
$env:FR_API_TOKEN = [System.Net.NetworkCredential]::new('', $secret).Password
.venv/Scripts/python -Im flightrec.cli demo .venv/demo.zip --timeout 1200
Remove-Item Env:FR_API_TOKEN
Remove-Variable secret
.venv/Scripts/python -Im flightrec.cli verify .venv/demo.zip
.venv/Scripts/python -Im flightrec.cli replay .venv/demo.zip
```

Additional commands after `python -Im flightrec.cli` use positional UUIDs.
The optional graph ID must match the graph used on the original request.

| Arguments | Result |
|---|---|
| suite validate PATH | Local validation and digest |
| suite import PROJECT NAME PATH | Import YAML or JSON |
| endpoint add PROJECT NAME | Local synthetic endpoint |
| run start PROJECT FILE | Enqueue a JSON request |
| run status, wait or cancel followed by PROJECT RUN | Inspect or control work |
| baseline create PROJECT RUN | Draft |
| baseline approve PROJECT SNAPSHOT | Explicit promotion |
| compare PROJECT SNAPSHOT RUN [GRAPH] | Detailed report |
| gate PROJECT SNAPSHOT RUN [GRAPH] | Safe CI summary with approval recheck |
| incident export PROJECT CASE FILE | New ZIP |
| verify FILE [--head DIGEST] | Offline file, membership and chain checks |
| replay FILE [--head DIGEST] | Also recompute available statistics |

Gate exits are 0 pass, 2 block, 3 inconclusive, 4 execution error and 5 warning.
Treat every nonzero as requiring attention. See [CI example](../../examples/ci/gate.yml).
Argument-parser usage errors may also exit 2. Run wait is an execution status
check only. Repeating an identical comparison reads its immutable result.
The gate endpoint also checks current baseline validity. Create new runs for
fresh evidence. Gate pass means no configured blocking condition was observed.

## API and data contracts

All new operations are project scoped under /api/v1/projects/{project_id}.
A member can read metadata. Editors can create comparisons, graph versions and
incident events and export cases. Administration is required for schedules,
payload expiry and audit. POST /comparisons accepts baseline_id, candidate_id,
optional graph_id, discovery_id and policy. Strict v1 permits raising minimum
from 30 through 120 and required coverage from 80 through 100 percent.
GET /comparisons/{id} returns both pinned windows, effects and reasons.
POST /gate accepts the same body. See the [generated API](openapi.json).

POST /graphs takes endpoint_id, suite_revision_id and links of contract_id,
component and workflow. Fixed typed levels exclude cycles by construction.
Any affected required path contributes its workflow once. GET /incidents/{id}
includes the latest 100 events. POST /incidents/{id}/events takes action and
reason. POST /incidents/{id}/export with {} returns a ZIP. Capture the matching
GET /ledger/head through an independently trusted channel immediately after export.
A later append changes the current head. Do not trust a head supplied solely
by the ZIP. This mechanism offers no signature or legal provenance guarantee.

Evidence v1 uses sorted, compact UTF-8 JSON, finite numbers, CPython 3.12 number
serialization and UTC ISO timestamps. The ledger links SHA-256 of versioned
envelopes containing project, actor, sequence, previous digest and body digest.
The export entry commits to case.json. The manifest binds filenames, lengths,
omissions and hashes. Six stored members, 8 MiB maximum and 10,000 chain entries.
No extraction or outbound calls. Re-analysis uses retained numeric and binary
signals, the pinned compatibility result and prior signal list. It cannot
regenerate omitted model output or independently recompute original contracts.
Replay reports partial or unavailable accordingly. Tool proposals never execute.

## Additional review controls

The synthetic simulator accepts probe names invoice, support and classifier
with optional suffixes such as invoice-001. Up to 100 unique names, 256
contracts and 1,800 total planned slots fit within the existing 64 KiB input
boundary. The suffix preserves capability checks. Repetitions 1–120 keep
the default profile. Exactly 600 selects sensitivity-v2 on a fresh suite
revision. No cross-profile baseline reuse. Expanded sampling and indexed
probes are unavailable for chat adapters. Fewer than 30 eligible slots per
probe cannot establish statistical coverage. The [operations guide](../operations.md)
covers checkpoints, withdrawal, sweep, recovery and TLS tests.
