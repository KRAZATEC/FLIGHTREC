# FLIGHTREC

![FLIGHTREC · Endpoint regression testing](docs/media/flightrec.svg)

[![FLIGHTREC checks](https://github.com/KRAZATEC/FLIGHTREC/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/KRAZATEC/FLIGHTREC/actions/workflows/ci.yml)
[Apache-2.0](LICENSE) · [Security](SECURITY.md) · [Production checklist](docs/status/production-acceptance.md)

[Inspect a run or start checks](https://github.com/KRAZATEC/FLIGHTREC/actions/workflows/ci.yml) · [Browse commits](https://github.com/KRAZATEC/FLIGHTREC/commits/main/)

**Would you ship an endpoint that returns valid JSON but the wrong invoice number?**
FLIGHTREC compares synthetic responses against an approved baseline, checks
application contracts, and shows which workflows a regression could affect.
Export the evidence and replay the decision offline.

[Try the simulator](#try-the-simulator) · [Predict a decision](#predict-a-decision) · [Explore the dashboard](#explore-the-dashboard) · [Run the full demo](#run-the-full-demo) · [Compare sampling plans](#compare-sampling-plans) · [Developer guides](#project-map)

> [!IMPORTANT]
> Use synthetic data only. Live providers are disabled. Production approval
> requires [host checks and independent review](docs/status/production-acceptance.md).

## Try the simulator

From a fresh checkout, install [uv](https://docs.astral.sh/uv/) 0.9.2 and run
the following commands with Python 3.12.12. The first setup needs registry
access. Once installed, this demo runs offline without Docker or API keys.

```sh
git clone https://github.com/KRAZATEC/FLIGHTREC.git
cd FLIGHTREC/backend
uv sync --locked
uv run --locked --offline python -Im flightrec.benchmark demo
```

Look for the scenario name, the decision, and the eligible sample count for
each probe. The demo command exits zero when the experiment runs successfully.
The [release gate](examples/ci/gate.yml) has separate exit codes below.

## Predict a decision

Choose a scenario and expand it to see the result. Each example comes from
the [synthetic suite](examples/suites/dev.yaml).

<details>
<summary>① The invoice note changes from “Paid” to “Payment received in full”. Ship it?</summary>

**🟠 Warn · exit 5.** The note grew enough to trigger a length warning.
The invoice still satisfies its contracts. Inspect the [feature rules](backend/flightrec/features/)
before deciding whether to accept this wording.

</details>

<details>
<summary>② The response omits currency but returns HTTP 200. Does transport success count?</summary>

**🔴 Block · exit 2.** The response is eligible for evaluation. The required
currency field is critical, so a verified omission can block a release even
before statistical confirmation. [Inspect the critical rule](examples/suites/dev.yaml).

</details>

<details>
<summary>③ Only 10 of 60 slots are present. What if every response is correct?</summary>

**⚪ Inconclusive · exit 3.** Coverage falls below the minimum. Look at
[run exclusions and budgets](docs/api/execution.md) before collecting more data.
The example CI gate stops here.

</details>

<details>
<summary>④ All required probes complete and the endpoint is unchanged. What does that prove?</summary>

**🟢 Pass · exit 0.** No blocking change was observed under the selected
policy. Small changes can still go undetected. [Compare the sample budgets](#compare-sampling-plans).

</details>

## Explore the dashboard

[![Synthetic dashboard showing 720 eligible samples and block, warn and pass decisions](docs/media/overview.png)](docs/api/investigations.md)

| Choose a task | Start here |
|---|---|
| Register an endpoint and approve a baseline | [Control plane](docs/api/control-plane.md) → [Execution](docs/api/execution.md) |
| Follow a contract violation to a workflow | [Investigation walkthrough](docs/api/investigations.md) → [Impact code](backend/flightrec/incidents/) |
| Verify a case on another machine | [Checkpoint procedure](docs/operations.md#independent-checkpoints) → [Verifier](backend/flightrec/evidence/) |
| Keep the dashboard running locally | [Persistent simulator](docs/operations.md#persistent-simulator) |

<details>
<summary>Open the mobile incident view</summary>

<img src="docs/media/incident.png" alt="Mobile incident list with the affected workflows and export button" width="390">

</details>

<details>
<summary>Trace the path from a probe to a release decision</summary>

```mermaid
flowchart LR
    A[Versioned probes] --> B[Budgeted simulator]
    B --> C[(PostgreSQL)]
    C --> D[Contract checks]
    E[Approved baseline] --> F[Comparison]
    D --> F
    F --> G{Release gate}
    G --> H[Pass]
    G --> I[Warn or block]
    G --> J[Inconclusive]
    I --> K[Incident and impact]
    K --> L[Export and replay]
```

Monitoring uses a separate discovery and confirmation pair. A policy can
block an explicit critical failure immediately. [Read the decision policy](docs/adrs/012-analysis-and-evidence.md).

</details>

## Run the full demo

Use CPython 3.12.12, uv 0.9.2, Node 22.20 or later in the 22 series, npm and
Docker with Linux containers. Run from the repository root in PowerShell 7.
The Docker images pin Python 3.12.16 with Alpine security updates. Use a private development machine. First installation needs registry access.

```powershell
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
$env:UV_PYTHON_INSTALL_DIR = "$PWD\.python"
Set-Location frontend
npm.cmd ci
node node_modules/@playwright/test/cli.js install chromium --only-shell
npm.cmd run build
npm.cmd run lint
npm.cmd test
Set-Location ../backend
uv sync --locked
.venv/Scripts/python check.py
.venv/Scripts/python integration.py
.venv/Scripts/python -I ../infra/drill.py
```

The last command uses a disposable isolated PostgreSQL database, loopback
API, worker, local Vite port 5173, Chromium and temporary test principals.
It explicitly approves only synthetic snapshots, measures API reads, tests
a separate restore and shuts down. See benchmark/results/drill.json and
the named demo ZIP, overview.png and incident.png in that directory.
Keep the browser port free. Budget several minutes. The dashboard and CLI
do not need a live provider. For repeatable interactive use follow the
[operator guide](docs/operations.md). On POSIX use npm and .venv/bin/python.

## Compare sampling plans

| Repetitions per probe | Planned calls per three-probe window | 5% changes confirmed | Study |
|---:|---:|---:|---|
| 60 | 180 | 1 / 800 | [Original holdout](docs/research/heldout.md) |
| 600 | 1,800 | 795 / 800 | [Fresh holdout](docs/research/validation-v2.md) |

These are separate synthetic studies. The expanded profile uses ten times
the calls and a three-point contract threshold. For a matched development
comparison, [run the sensitivity experiment](#investigate-weak-changes).

For synthetic runs make a new revision of examples/suites/dev.yaml with
repetitions set to 600. Approve a new matching baseline. A three-probe
window requires 1,800 calls and the initial token allowance shown by the
estimate. The API rejects insufficient caps. Keep 60 for the ordinary demo.
The [validation report](docs/research/validation-v2.md) explains the cost,
the fresh holdout and how to rerun development benchmarks.

For a local workload drill add --scale to the last command above.
For the production-profile fixture build flightrec-check then run
`./infra/assurance.ps1` from the root using PowerShell 7.4 or newer.
This ephemeral test requires no real credentials.

## Project map

- [Configuration, projects and tokens](docs/api/control-plane.md)
- [Execution and approval](docs/api/execution.md)
- [Analysis, evidence, CLI and dashboard](docs/api/investigations.md)
- [OpenAPI](docs/api/openapi.json) and [architecture](docs/architecture/overview.md)
- [Recovery and deployment boundaries](docs/operations.md)
- [Implementation status and evidence](docs/implementation-status.md)

## Reproduce from the repository root

Use uv 0.9.2 and CPython 3.12.12 ([Python support table](https://devguide.python.org/versions/)).
Initial tool and dependency downloads need network or a populated cache. No API key,
database or dotenv file is needed. The PowerShell paths below reuse workspace-local
tools. Use a clean checkout for a fresh installation.

```powershell
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
$env:UV_PYTHON_INSTALL_DIR = "$PWD\.python"
uv python install 3.12.12 --no-bin
Set-Location backend
uv sync --locked
uv lock --check --offline
.venv/Scripts/python -Im flightrec
.venv/Scripts/python check.py
uv build --offline --no-build-isolation
```

On POSIX use the same uv commands in backend, with default uv directories and
.venv/bin/python in place of .venv/Scripts/python. For subsequent cached installs
use `uv sync --locked --offline`. Run each command only after the last succeeds.
For cleanup discard the disposable checkout or virtual environment. Keep uv.lock.

Expected smoke output

```text
flightrec 0.0.0 | dev | external providers, scheduling and raw storage off
```

The environment example documents the only allowed FLIGHTREC_ values. Overrides
outside this set exit 4 without echoing the setting. No .env file is loaded.
For individual checks from backend, substitute the virtual environment interpreter
for python or activate it with `. .venv/Scripts/Activate.ps1` on PowerShell.

```text
python -Im ruff check .
python -Im ruff format --check .
python -Im mypy flightrec tests check.py
python -Im pytest tests/unit -q
```

## PostgreSQL and API verification

After the offline check, from backend with Docker Desktop running Linux containers

```powershell
.venv/Scripts/python -Im pytest tests/security -q
.venv/Scripts/python integration.py
```

The second command creates and cleans up an isolated real PostgreSQL database.
The ordinary check.py command runs the unit and offline security suites only.
Use the [control-plane guide](docs/api/control-plane.md) to start the persistent
development service, bootstrap an operator and create a project. The offline smoke
command expects a clean environment without database variables.

## Run the experiment

From backend after locked installation, on PowerShell

```powershell
.venv/Scripts/python -Im flightrec.benchmark demo
New-Item -ItemType Directory -Force ../benchmark/results | Out-Null
.venv/Scripts/python -Im flightrec.benchmark demo --json > ../benchmark/results/demo.json
.venv/Scripts/python -Im flightrec.benchmark dev > ../benchmark/results/dev.json
.venv/Scripts/python -Im flightrec.benchmark case 50 > ../benchmark/results/case50.json
```

On POSIX use .venv/bin/python and mkdir -p ../benchmark/results. Use PowerShell 7
for UTF-8 redirection. Keep generated results local. A successful experiment exits
0 even when a synthetic release is blocked. Invalid commands or fixtures exit 4.
The development command runs 320 trajectories and
emits one JSON document. Inspect scores, strata and rows. The case command accepts
a development index 0–319 and regenerates the four comparisons and release result.
Compare its digests with the corresponding row in dev.json. See the
[Phase 1 report](docs/status/phase-1.md) for measured limitations and
[experiment design](docs/adrs/008-research.md) for the input format.

## Investigate weak changes

From backend, after creating the results directory as above

```powershell
.venv/Scripts/python -Im flightrec.benchmark sensitivity > ../benchmark/results/paired.json
.venv/Scripts/python -Im flightrec.benchmark sensitivity 50 > ../benchmark/results/replay-50.json
```

This optional study runs two fixed budgets on the original development split plus
noisy controls. It can take several minutes. Read original_budget and expanded_budget
separately. Within each, original covers the 320 trajectories and noisy covers 200
additional development trajectories. The report includes a four-way comparison of
sample sizes and contract thresholds. The review signal cannot change the gate.
Use sensitivity INDEX (0–519) to replay one paired case. Case 50 is a weak invoice
omission, 320 is a stationary noisy classifier and 420 is a changed noisy classifier.
See the [study report](docs/status/phase-1-sensitivity.md) before interpreting results.

## Docker and CI

With a Linux container engine, from a clean repository root on PowerShell or POSIX

```text
docker build -f infra/Dockerfile.check -t flightrec-check .
docker run --rm --network none flightrec-check
```

From the root, run `python3 backend/integration.py --container` with Python 3.12
(or backend/.venv/Scripts/python on Windows) for the additional isolated PostgreSQL
job. The image installs locked tooling at build time. CI uses the same non-root offline
check command with read-only repository permissions and no provider secrets.
If Docker cannot traverse local caches on Windows, use a fresh source-only directory
including .env.example, docs/api/openapi.json and the dotfiles.

## Review guide

- [Foundation report](docs/status/phase-0.md) and [traceability](docs/traceability.md)
- [Architecture](docs/architecture/overview.md), [schemas](docs/architecture/schemas.md)
  and [pending owner decisions](docs/adrs/007-release.md)
- [Security](SECURITY.md), [protocol](docs/research/protocol.md) and [related work](docs/research/related-work.md)
- [Specification originals](docs/spec/) and [implementation status](docs/implementation-status.md)

Project code uses [Apache-2.0](LICENSE). The repository is private. Deployment is a separate operation.
